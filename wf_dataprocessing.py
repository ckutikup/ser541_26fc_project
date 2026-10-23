import itertools
import json
import re
from pathlib import Path

import pandas as pd

from wf_dataprocessing_commands import (
    as_target,
    category_of,
    expand_scripts,
    trivial_if,
    walk,
)
from wf_dataprocessing_yaml import load_yaml

ROOT = Path(__file__).resolve().parent
ORIGINAL = ROOT / "data_original"
PROCESSED = ROOT / "data_processed"
CATEGORIES = ["test", "lint", "typecheck", "format", "build"]
NOT_CHECKS = re.compile(r"^(dev|start|serve|watch|preview|storybook|clean|release|publish|prepare|postinstall|install"
                        r"|setup|bootstrap|changeset|version|docs|generate|gen|codegen)(\b|:|-|$)")
# a hidden step that looks like one of these could be running any kind of check
CHECK_LIKE = {"lint", "test", "typecheck", "format", "combined"}


def base_name(name):
    # lint:fix / format:write are the write mode of the same check
    return re.sub(r"[:-](fix|write)$", "", name)


def check_variants(name):
    # names CI uses for the same check: lint:fix -> lint, format -> format:check
    base = base_name(name)
    names = {name, base}
    if category_of(base) == "format":
        names |= {f"{base}:check", f"{base}-check", f"check:{base}", f"check-{base}"}
    return names

# local actions/workflows; a few repos write "$/.github/..." instead of "./.github/..."
LOCAL = ("./", "$/")

# actions that run a check themselves instead of through a run: step
CHECK_ACTIONS = {"cypress-io/github-action": "cypress", "reviewdog/action-eslint": "eslint",
                 "biomejs/setup-biome": None}


def code_snippets(markdown):
    # commands in instruction files are written as code, either fenced blocks or `inline`
    snippets = []
    prose = []
    block = None
    for line in markdown.splitlines():
        if line.strip().startswith(("```", "~~~")):
            # fences open and close in turn, indentation isn't always consistent
            if block is None:
                block = []
            else:
                snippets.append("\n".join(block))
                block = None
        elif block is not None:
            block.append(line)
        else:
            prose.append(line)
    for line in prose:
        for code in re.findall(r"`([^`\n]+)`", line):
            # a lone tool name in prose like `vitest` is a mention, not a command
            if " " in code.strip():
                snippets.append(code)
    return snippets


def read_instructions(folder):
    texts = {}
    for name in ["AGENTS.md", "CLAUDE.md"]:
        p = folder / name
        if p.is_file():
            texts[name] = p.read_text(errors="replace")
    # a lot of repos make CLAUDE.md a copy/link of AGENTS.md, count that text once
    if len(texts) == 2 and texts["AGENTS.md"].strip() == texts["CLAUDE.md"].strip():
        del texts["CLAUDE.md"]
    return texts


def script_category(name, scripts, kind):
    if kind == "tool":
        return category_of(name)
    cat = category_of(name)
    if cat:
        return cat
    if NOT_CHECKS.match(name):
        # dev servers, setup, release scripts etc. aren't validation even if they call a build
        return ""
    # names like "check" or "ci" say nothing, look at what the script actually runs
    e = expand_scripts(name, scripts)
    found = {category_of(t) for t in e["tools"]} | {category_of(n) for n in e["names"] - {name}}
    found |= {category_of(n.split("|")[1]) for n in e["pkg"]}
    found.discard("")
    if len(found) == 1:
        return found.pop()
    if len(found) > 1:
        return "combined"
    return ""


def documented_requirements(repo, texts, scripts):
    reqs = {}
    for fname, text in texts.items():
        for snippet in code_snippets(text):
            for scope, kind, name, _, seg in walk(snippet):
                if kind is None or not name or name.endswith("*"):
                    continue
                # skip junk like "test)" picked up from prose
                if kind == "script" and not re.fullmatch(r"[\w:.@/-]+", name):
                    continue
                kind, name = as_target(kind, name, scripts)
                cat = script_category(name, scripts, kind)
                if not cat:
                    continue
                key = (kind, name, scope)
                if key not in reqs:
                    reqs[key] = {"repo": repo, "kind": kind, "target": name, "category": cat,
                                 "scope": scope.split(":")[0], "scope_dir": scope.partition(":")[2],
                                 "source_file": fname, "example": seg[:120],
                                 "in_root_scripts": kind == "script" and name in scripts}
    # the same command documented for the root and for a package: keep the root one
    for key in [k for k in reqs if k[2] != "root"]:
        if (key[0], key[1], "root") in reqs:
            del reqs[key]
    return list(reqs.values())


def triggers(wf):
    on = wf.get("on", wf.get("true"))
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return dict.fromkeys(on)
    if isinstance(on, dict):
        return on
    return {}


def is_true(value):
    return value is not None and str(value).strip().lower() not in ("false", "")


def working_dir(node, default):
    # defaults.run.working-directory on a workflow or job
    if not isinstance(node, dict):
        return default
    run = (node.get("defaults") or {}).get("run") if isinstance(node.get("defaults"), dict) else None
    if isinstance(run, dict) and isinstance(run.get("working-directory"), str):
        return run["working-directory"]
    return default


def collect_steps(repo_dir, wf_name, wf, path_filtered, scripts, rows, depth=0, inputs=None):
    jobs = wf.get("jobs") or {}
    if not isinstance(jobs, dict):
        return
    wf_dir = working_dir(wf, "")
    for job_id, job in jobs.items():
        if not isinstance(job, dict):
            continue
        job_cond = not trivial_if(job.get("if"), current_repo)
        job_soft = is_true(job.get("continue-on-error"))
        uses = job.get("uses")
        if isinstance(uses, str):
            if uses.startswith(LOCAL) and depth < 3:
                called = repo_dir / "workflows" / Path(uses).name
                if called.is_file():
                    inner = load_yaml(called.read_text(errors="replace"))
                    if isinstance(inner, dict):
                        start = len(rows)
                        collect_steps(repo_dir, wf_name, inner, path_filtered, scripts, rows, depth + 1,
                                      job.get("with"))
                        for r in rows[start:]:
                            r["conditional"] = r["conditional"] or job_cond
                            r["allow_failure"] = r["allow_failure"] or job_soft
                        continue
            row = step_row(wf_name, job_id, -1, "", job_cond or path_filtered, job_soft, scripts, "")
            # external reusable workflow, we can't see inside it so it could run any check
            row["opaque_cats"] = {"external"}
            rows.append(row)
            continue
        steps = job.get("steps") or []
        if not isinstance(steps, list):
            continue
        add_steps(repo_dir, wf_name, job_id, steps, job_cond or path_filtered, job_soft, scripts, rows, depth,
                  inputs, working_dir(job, wf_dir))


def fill_inputs(run, inputs):
    # reusable workflows / composite actions can get the command passed in as an input
    if not isinstance(inputs, dict):
        return run
    for key, value in inputs.items():
        if isinstance(value, str):
            run = re.sub(r"\$\{\{\s*inputs\." + re.escape(str(key)) + r"\s*\}\}", lambda _m, v=value: v, run)
    return run


def add_steps(repo_dir, wf_name, job_id, steps, cond, soft, scripts, rows, depth, inputs=None, wd=""):
    for i, step in enumerate(steps):
        if not isinstance(step, dict):
            continue
        step_cond = cond or not trivial_if(step.get("if"), current_repo)
        step_soft = soft or is_true(step.get("continue-on-error"))
        if isinstance(step.get("parallel"), list):
            # newer "parallel:" step groups hold normal steps inside
            add_steps(repo_dir, wf_name, job_id, step["parallel"], step_cond, step_soft, scripts, rows, depth,
                      inputs, wd)
            continue
        run = step.get("run")
        uses = step.get("uses")
        step_wd = step.get("working-directory") if isinstance(step.get("working-directory"), str) else wd
        if isinstance(run, str):
            run = fill_inputs(run, inputs)
            rows.append(step_row(wf_name, job_id, i, run, step_cond, step_soft, scripts, step_wd))
        elif isinstance(uses, str) and uses.startswith(LOCAL) and depth < 3:
            # local composite action, read its steps too
            action_dir = repo_dir / "actions" / Path(uses).name
            action_file = next((p for p in [action_dir / "action.yml", action_dir / "action.yaml"] if p.is_file()),
                               None)
            if action_file is not None:
                action = load_yaml(action_file.read_text(errors="replace"))
                inner = (action.get("runs") or {}).get("steps") if isinstance(action, dict) else None
                if isinstance(inner, list):
                    add_steps(repo_dir, wf_name, job_id, inner, step_cond, step_soft, scripts, rows, depth + 1,
                              step.get("with"), wd)
        elif isinstance(uses, str):
            base = uses.split("@")[0]
            tool = CHECK_ACTIONS.get(base)
            if tool:
                row = step_row(wf_name, job_id, i, "", step_cond, step_soft, scripts, wd)
                row["tools"] = {tool}
                rows.append(row)


def names_a_file(seg):
    # a positional argument that is a source file, skipping values of config flags
    toks = seg.split()
    for prev, tok in itertools.pairwise(toks):
        if "config" in prev or prev in ("-c", "--project", "-p"):
            continue
        if re.search(r"\.(test|spec)\.[cm]?[jt]sx?$|^[\w./-]+/[\w.-]+\.[cm]?[jt]sx?$", tok):
            return True
    return False


def step_row(wf_name, job_id, idx, run, cond, soft, scripts, wd):
    # scripts/tools: what the step runs at the repo root
    # pkg_scripts/pkg_tools: what it runs inside a package (scope|name), bodies unknown
    # opaque_cats: kinds of check that commands we can't follow look like (shell scripts, make, node files)
    row = {"workflow": wf_name, "job": job_id, "step": idx, "run": run[:200], "scripts": set(),
           "pkg_scripts": set(), "tools": set(), "pkg_tools": set(), "opaque_cats": set(),
           "conditional": cond, "allow_failure": soft}
    base = "root" if wd in ("", ".", "./") else "sub:" + wd.strip("./")
    for scope, kind, target, op, seg in walk(run, base):
        if op:
            row["opaque_cats"].add(category_of(seg) or "unknown")
        if kind is None:
            continue
        kind, target = as_target(kind, target, scripts)
        if scope == "root" and names_a_file(seg):
            # "npm test -- test/one.test.ts" only runs part of the check
            scope = "narrow"
        if scope != "root":
            row["pkg_tools" if kind == "tool" else "pkg_scripts"].add(f"{scope}|{target}")
        elif kind == "tool":
            row["tools"].add(target)
        elif target in scripts:
            e = expand_scripts(target, scripts)
            row["scripts"] |= e["names"]
            row["pkg_scripts"] |= e["pkg"]
            row["tools"] |= e["tools"]
            if e["opaque"]:
                row["opaque_cats"].add(category_of(target) or "unknown")
        else:
            # script that isn't in the root package.json, same command as the docs though
            row["scripts"].add(target)
            row["opaque_cats"].add(category_of(target) or "unknown")
    return row


current_repo = ""


def ci_steps(repo_dir, scripts, repo=""):
    global current_repo
    current_repo = repo
    rows = []
    pr_workflows = 0
    for wf_path in sorted((repo_dir / "workflows").glob("*.y*ml")):
        wf = load_yaml(wf_path.read_text(errors="replace"))
        if not isinstance(wf, dict):
            continue
        trig = triggers(wf)
        pr = [t for t in ("pull_request", "pull_request_target") if t in trig]
        if not pr:
            continue
        pr_workflows += 1
        # paths / paths-ignore on the PR trigger means the workflow only runs for some PRs
        path_filtered = all(isinstance(trig[t], dict) and ("paths" in trig[t] or "paths-ignore" in trig[t])
                            for t in pr)
        # branches / branches-ignore limit which base branches the PR can target.
        # kept as its own flag, it isn't counted as conditional (most repos only run CI for PRs into main)
        branch_filtered = all(isinstance(trig[t], dict) and ("branches" in trig[t] or "branches-ignore" in trig[t])
                              for t in pr)
        start = len(rows)
        collect_steps(repo_dir, wf_path.name, wf, path_filtered, scripts, rows)
        for r in rows[start:]:
            r["path_filtered"] = path_filtered
            r["branch_filtered"] = branch_filtered
    return rows, pr_workflows


def flags(hit_groups):
    # hit_groups: for each part of the requirement, the CI steps that run that part.
    # a part is soft if none of its steps runs unconditionally without continue-on-error.
    def every(group, key):
        return all(s[key] for s in group)
    soft = any(all(s["conditional"] or s["allow_failure"] for s in g) for g in hit_groups)
    return {"conditional": any(every(g, "conditional") for g in hit_groups),
            "allow_failure": any(every(g, "allow_failure") for g in hit_groups),
            "path_filtered": any(every(g, "path_filtered") for g in hit_groups),
            "branch_filtered": any(every(g, "branch_filtered") for g in hit_groups),
            "soft": soft}


def cover(name, scripts, steps, use_tools, seen=None):
    """Find CI steps covering a root script. Returns a list of step groups, one per part, or None.

    A script is covered if CI runs it (or its fix/check variant) by name, or if every part
    it runs is covered: each root script it calls, each package hand-off it makes, and
    (when use_tools is on) each check tool it calls directly.
    """
    seen = set() if seen is None else seen
    hits = [s for s in steps if check_variants(name) & s["scripts"]]
    if hits:
        return [hits]
    if name not in scripts or name in seen:
        return None
    seen.add(name)
    groups = []
    for hook in (f"pre{name}", name, f"post{name}"):
        body = scripts.get(hook)
        if not isinstance(body, str):
            continue
        for scope, kind, target, op, _ in walk(body):
            if op:
                return None
            if kind is None:
                continue
            kind, target = as_target(kind, target, scripts)
            if scope != "root":
                group = [s for s in steps if f"{scope}|{target}" in s["pkg_scripts"]]
            elif kind == "tool":
                if not category_of(target):
                    return None
                group = [s for s in steps if target in s["tools"]] if use_tools else []
            else:
                inner = cover(target, scripts, steps, use_tools, seen)
                if inner is None:
                    return None
                groups += inner
                continue
            if not group:
                return None
            groups.append(group)
    return groups or None


def match(req, scripts, steps):
    target = req["target"]
    scope = req["scope"] if req["scope"] == "root" else f"{req['scope']}:{req['scope_dir']}"
    result = {"status": "", "match_type": "", "n_matching_steps": 0, "conditional": None,
              "allow_failure": None, "path_filtered": None, "branch_filtered": None, "soft": None,
              "unresolved_reason": ""}
    known = req["kind"] == "script" and target in scripts
    e = expand_scripts(target, scripts) if known else {"names": set(), "pkg": set(), "tools": set(),
                                                       "opaque": req["kind"] == "script"}
    req_tools = {target} if req["kind"] == "tool" else {t for t in e["tools"] if category_of(t)}
    # CI running a narrower named version (test:unit for test) doesn't prove the whole check runs
    variant = any(n.startswith(target + ":") for s in steps for n in s["scripts"])

    groups, how = None, ""
    if scope != "root":
        hit = [s for s in steps if f"{scope}|{target}" in s["pkg_scripts"]]
        groups, how = ([hit], "script") if hit else (None, "")
    elif req["kind"] == "tool":
        hit = [s for s in steps if target in s["tools"]]
        groups, how = ([hit], "tool") if hit else (None, "")
    else:
        if any(target in s["scripts"] for s in steps):
            groups, how = [[s for s in steps if target in s["scripts"]]], "script"
        elif any(check_variants(target) & s["scripts"] for s in steps):
            groups, how = [[s for s in steps if check_variants(target) & s["scripts"]]], "variant"
        else:
            groups = cover(target, scripts, steps, use_tools=not variant)
            how = "parts"
    if groups:
        n = len({id(s) for g in groups for s in g})
        result.update(status="matched", match_type=how, n_matching_steps=n, **flags(groups))
        return result

    # not matched: decide whether we can actually say it's missing
    req_pkg_names = {target} | {n.split("|")[1] for n in e["pkg"]}
    in_pkg = any(n.split("|")[1] in req_pkg_names for s in steps for n in s["pkg_scripts"]) or any(
        n.split("|")[1] in req_tools for s in steps for n in s["pkg_tools"])
    # CI running the same kind of check inside a package (body unknown) could be this check too
    in_pkg = in_pkg or any(category_of(n.split("|")[1]) == req["category"]
                           for s in steps for n in s["pkg_scripts"] | s["pkg_tools"])
    hidden = any("external" in s["opaque_cats"] or req["category"] in s["opaque_cats"]
                 or s["opaque_cats"] & CHECK_LIKE or (req["category"] == "combined" and s["opaque_cats"] - {"unknown"})
                 for s in steps)
    if scope != "root":
        reason = "package-level command"
    elif variant or in_pkg:
        reason = "CI runs a narrower or package-level version"
    elif req["kind"] == "script" and not known:
        reason = "script not in root package.json"
    elif e["opaque"] or e["pkg"]:
        reason = "script runs code we can't follow"
    elif hidden:
        reason = "CI has a step we can't see into"
    else:
        result["status"] = "missing"
        return result
    result.update(status="unresolved", unresolved_reason=reason)
    return result


def package_manager(pkg, steps):
    pm = str(pkg.get("packageManager", "")).split("@")[0]
    if pm:
        return pm
    counts = {}
    for s in steps:
        for word in ("pnpm", "yarn", "bun", "npm"):
            if re.search(rf"\b{word}\b", s["run"]):
                counts[word] = counts.get(word, 0) + 1
    return max(counts, key=counts.get) if counts else "npm"


def main():
    PROCESSED.mkdir(exist_ok=True)
    log = pd.read_csv(ORIGINAL / "selection_log.csv")
    eligible = log[log["eligible"]]

    repo_rows, req_rows, step_rows = [], [], []
    for _, info in eligible.iterrows():
        repo = info["repo"]
        folder = ORIGINAL / "repos" / repo.replace("/", "__")
        pkg = json.loads((folder / "package.json").read_text(errors="replace"))
        scripts = pkg.get("scripts") or {}
        texts = read_instructions(folder)
        steps, n_pr = ci_steps(folder, scripts, repo)
        reqs = documented_requirements(repo, texts, scripts)
        for r in reqs:
            r.update(match(r, scripts, steps))
        req_rows += reqs

        for s in steps:
            row = {k: (" ".join(sorted(v)) if isinstance(v, set) else v) for k, v in s.items()}
            step_rows.append({"repo": repo, **row})

        statuses = [r["status"] for r in reqs]
        matched = [r for r in reqs if r["status"] == "matched"]
        files = info["instruction_files"].split(";")
        repo_rows.append({
            "repo": repo,
            "sha": info["sha"],
            "instr_file": "both" if len(files) == 2 else files[0],
            "instr_lines": sum(len(t.splitlines()) for t in texts.values()),
            "pkg_manager": package_manager(pkg, steps),
            "n_scripts": len(scripts),
            "n_pr_workflows": n_pr,
            "n_pr_run_steps": sum(1 for s in steps if s["step"] >= 0 and s["run"]),
            "n_requirements": len(reqs),
            "n_matched": statuses.count("matched"),
            "n_missing": statuses.count("missing"),
            "n_unresolved": statuses.count("unresolved"),
            "match_rate": len(matched) / len(reqs) if reqs else None,
            "soft_rate": sum(r["soft"] for r in matched) / len(matched) if matched else None,
        })

    repos = pd.DataFrame(repo_rows)
    reqs = pd.DataFrame(req_rows)
    steps = pd.DataFrame(step_rows)
    repos.to_csv(PROCESSED / "repos.csv", index=False)
    reqs.to_csv(PROCESSED / "requirements.csv", index=False)
    steps.to_csv(PROCESSED / "ci_steps.csv", index=False)
    print(f"{len(repos)} repos, {len(reqs)} documented requirements, {len(steps)} CI steps")


if __name__ == "__main__":
    main()
