import csv
import datetime as dt
import hashlib
import posixpath
import shutil
import subprocess
import tempfile
from pathlib import Path

from wf_dataprocessing_yaml import load_yaml

ROOT = Path(__file__).resolve().parent
CANDIDATES = ROOT / "candidates.txt"
OUT = ROOT / "data_original"
REPOS_OUT = OUT / "repos"
LOG = OUT / "selection_log.csv"
HASHES = OUT / "file_hashes.csv"
INSTRUCTION_FILES = ["AGENTS.md", "CLAUDE.md"]


def git(args, cwd, text=True):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=text, timeout=300)


def has_pr_trigger(text):
    try:
        wf = load_yaml(text)
    except Exception:
        return False
    if not isinstance(wf, dict):
        return False
    on = wf.get("on", wf.get("true"))
    if isinstance(on, str):
        on = [on]
    if isinstance(on, list | dict):
        return any(t in on for t in ("pull_request", "pull_request_target"))
    return False


def fetch(repo, workdir, sha):
    # shallow fetch of one commit without file contents, blobs get pulled when we read them
    dest = workdir / repo.replace("/", "__")
    dest.mkdir()
    git(["init", "-q"], dest)
    git(["remote", "add", "origin", f"https://github.com/{repo}.git"], dest)
    r = git(["fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", sha or "HEAD"], dest)
    if r.returncode != 0:
        return None
    # sparse checkout of root files + .github downloads those blobs in one go
    git(["sparse-checkout", "set", "--no-cone", "/*", "!/*/", "/.github/"], dest)
    git(["checkout", "-q", "FETCH_HEAD"], dest)
    return dest


def list_files(dest):
    # path -> (mode, blob id) for every file in the commit
    out = git(["ls-tree", "-r", "FETCH_HEAD"], dest).stdout
    files = {}
    for line in out.splitlines():
        meta, path = line.split("\t", 1)
        mode, _, blob = meta.split()
        files[path] = (mode, blob)
    return files


def read_blob(dest, files, path):
    """Return (bytes, real path). Follows symlinks (some repos link CLAUDE.md -> AGENTS.md)."""
    for _ in range(5):
        mode, blob = files[path]
        data = git(["cat-file", "blob", blob], dest, text=False).stdout
        if mode != "120000":
            return data, path
        path = posixpath.normpath(posixpath.join(posixpath.dirname(path), data.decode().strip()))
        if path not in files:
            return None, path
    return None, path


def wanted(path):
    if path in ("package.json", *INSTRUCTION_FILES):
        return True
    if path.startswith(".github/workflows/") and path.count("/") == 2 and path.endswith((".yml", ".yaml")):
        return True
    return path.startswith(".github/actions/") and path.endswith(("/action.yml", "/action.yaml"))


def check_repo(repo, workdir, today, pinned_sha):
    row = {"repo": repo, "sha": "", "commit_date": "", "snapshot_date": today, "instruction_files": "",
           "claude_is_link": "", "n_workflows": 0, "n_pr_workflows": 0, "eligible": False, "reason": ""}
    dest = fetch(repo, workdir, pinned_sha)
    if dest is None:
        row["reason"] = "clone failed"
        return row, None, {}
    log = git(["log", "-1", "--format=%H %cI", "FETCH_HEAD"], dest).stdout.split()
    row["sha"], row["commit_date"] = log[0], log[1]
    files = list_files(dest)

    found = [f for f in INSTRUCTION_FILES if f in files]
    row["instruction_files"] = ";".join(found)
    row["claude_is_link"] = "CLAUDE.md" in files and files["CLAUDE.md"][0] == "120000"
    workflows = [p for p in files if wanted(p) and p.startswith(".github/workflows/")]
    pr = [p for p in workflows if has_pr_trigger(read_blob(dest, files, p)[0].decode(errors="replace"))]
    row["n_workflows"], row["n_pr_workflows"] = len(workflows), len(pr)

    if not row["commit_date"].startswith("2026"):
        row["reason"] = "no 2026 commit"
    elif "package.json" not in files:
        row["reason"] = "no root package.json"
    elif not found:
        row["reason"] = "no root AGENTS.md or CLAUDE.md"
    elif not pr:
        row["reason"] = "no pull request workflow"
    else:
        row["eligible"] = True
    return row, dest, files


def save_snapshot(repo, sha, dest, files, hash_rows):
    target = REPOS_OUT / repo.replace("/", "__")
    for path in sorted(p for p in files if wanted(p)):
        data, real_path = read_blob(dest, files, path)
        if data is None:
            continue
        # keep folder names short: workflows/ and actions/ instead of .github/...
        local = target / path.replace(".github/", "")
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(data)
        hash_rows.append({
            "repo": repo,
            "sha": sha,
            "file": local.relative_to(ROOT).as_posix(),
            "source_path": real_path,
            "url": f"https://raw.githubusercontent.com/{repo}/{sha}/{real_path}",
            "md5": hashlib.md5(data).hexdigest(),
        })


def main():
    today = dt.date.today().isoformat()
    repos = [line.strip() for line in CANDIDATES.read_text().splitlines() if line.strip()]

    # if we already have a log, fetch the same commits again so the data comes out the same.
    # delete data_original/selection_log.csv to take a new snapshot instead
    pinned, old_dates = {}, {}
    if LOG.exists():
        with LOG.open() as f:
            for r in csv.DictReader(f):
                pinned[r["repo"]] = r["sha"] or None
                old_dates[r["repo"]] = r["snapshot_date"]

    if REPOS_OUT.exists():
        shutil.rmtree(REPOS_OUT)
    REPOS_OUT.mkdir(parents=True)

    rows, hash_rows = [], []
    seen = {}
    with tempfile.TemporaryDirectory() as tmp:
        for n, repo in enumerate(repos, 1):
            row, dest, files = check_repo(repo, Path(tmp), old_dates.get(repo, today), pinned.get(repo))
            # renamed repos redirect, so the same repo can show up under two names
            if row["eligible"] and row["sha"] in seen:
                row["eligible"] = False
                row["reason"] = f"duplicate of {seen[row['sha']]}"
            elif row["eligible"]:
                seen[row["sha"]] = repo
                save_snapshot(repo, row["sha"], dest, files, hash_rows)
            if dest is not None:
                shutil.rmtree(dest)
            print(f"[{n}/{len(repos)}] {repo}: {'eligible' if row['eligible'] else row['reason']}")
            rows.append(row)

    with LOG.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    with HASHES.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(hash_rows[0].keys()))
        writer.writeheader()
        writer.writerows(hash_rows)
    print(f"{sum(r['eligible'] for r in rows)} eligible out of {len(rows)}, {len(hash_rows)} files saved")


if __name__ == "__main__":
    main()
