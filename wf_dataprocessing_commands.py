import re
import shlex

# Turning shell command text into "targets". A target is either a package.json
# script ("script", name) or a tool that gets run directly ("tool", name).
# The same code is used for commands in AGENTS.md/CLAUDE.md and for run: steps in CI.

PACKAGE_MANAGERS = {"npm", "pnpm", "yarn", "bun", "npx", "pnpx", "bunx"}

# pm subcommands that are not scripts (install, add, etc.)
PM_BUILTINS = {
    "install", "i", "ci", "add", "remove", "rm", "uninstall", "update", "up", "upgrade", "why", "list", "ls",
    "store", "outdated", "publish", "pack", "link", "unlink", "import", "rebuild", "prune", "fetch",
    "dedupe", "patch", "patch-commit", "audit", "config", "env", "init", "setup", "licenses", "deploy",
    "approve-builds", "create", "info", "set", "plugin", "constraints", "cache", "version", "login",
    "logout", "whoami", "pm", "x", "help", "-v", "--version", "self-update", "node", "doctor",
}

# check tools that people call directly or through npx / pnpm exec
KNOWN_TOOLS = {
    "tsc", "tsgo", "vue-tsc", "svelte-check", "eslint", "oxlint", "biome", "prettier", "dprint", "oxfmt",
    "vitest", "jest", "mocha", "ava", "playwright", "cypress", "stylelint", "knip", "publint", "tsup",
    "rollup", "webpack", "vite", "tsdown", "unbuild", "turbo", "nx", "lerna", "astro", "next", "tsx",
    "markdownlint", "markdownlint-cli2", "cspell", "attw", "wireit", "ultra", "moon", "rslint", "rstest",
}

# order matters, the first match wins
CATEGORY_PATTERNS = [
    ("typecheck", r"typecheck|type-check|check-types|types?:check|check:types?|\btsc\b|tsgo|vue-tsc|svelte-check"
                  r"|astro check|^types$|^test:types$|\battw\b"),
    ("format", r"format|prettier|\bfmt\b|dprint|oxfmt"),
    ("lint", r"lint|eslint|oxlint|biome|stylelint|knip|fallow|cspell|spell"),
    ("test", r"test|vitest|jest|mocha|playwright|cypress|\bava\b|e2e|\bspec\b|rstest"),
    ("build", r"build|compile|bundle|tsup|rollup|webpack|tsdown|unbuild|^vite$|^next$"),
]

TRIVIAL_IF = re.compile(r"^\$?\{?\{?\s*(always|success|!\s*cancelled)\(\)\s*\}?\}?$")


def category_of(text):
    text = text.lower()
    for cat, pattern in CATEGORY_PATTERNS:
        if re.search(pattern, text):
            return cat
    return ""


def split_segments(text):
    # break a shell snippet into simple commands
    text = text.replace("\\\n", " ")
    # ${{ ... }} expressions can hold || and quotes that confuse the split
    text = re.sub(r"\$\{\{.*?\}\}", "EXPR", text)
    segments = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        line = re.sub(r"^\$\s+", "", line)
        for part in re.split(r"&&|\|\||;|\|", line):
            part = part.strip()
            if part:
                segments.append(part)
    return segments


def tokens_of(segment):
    try:
        toks = shlex.split(segment)
    except ValueError:
        toks = segment.split()
    # drop env assignments like CI=true and wrappers like "time"
    wrappers = ("time", "sudo", "env", "exec", "cross-env", "cross-env-shell")
    while toks and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[0]) or toks[0] in wrappers):
        toks = toks[1:]
    return toks


def tool_name(tok):
    tok = tok.split("/")[-1] if tok.startswith("@") else tok
    tok = re.sub(r"@[\w.^~-]+$", "", tok)
    tok = tok.replace("./node_modules/.bin/", "").replace("node_modules/.bin/", "")
    if tok in ("markdownlint-cli2", "markdownlint-cli"):
        return "markdownlint"
    if tok == "are-the-types-wrong":
        return "attw"
    if tok == "tsgo":
        # native port of tsc, same type check
        return "tsc"
    if tok in ("vp", "vite-plus"):
        return "vite"
    if tok == "bazelisk":
        return "bazel"
    return tok


def multi_script_runner(toks):
    # run-s / run-p / npm-run-all / turbo / nx / lerna / wireit style: list of script names
    head = toks[0]
    # drop flag values ("--filter web") so they don't look like script names
    value_flags = {"--filter", "-F", "--scope", "--concurrency", "--cache-dir", "--output-logs", "--log-order",
                   "--cache", "--since", "--ignore", "-p", "--projects", "--exclude", "--base", "--head", "-c",
                   "--configuration", "--parallel", "--max-parallel"}
    kept, skip = [], False
    for t in toks[1:]:
        if skip:
            skip = False
            continue
        if t in value_flags:
            skip = True
            continue
        kept.append(t)
    # quoted args like "lint-eslint ." carry their own arguments, keep the first word
    args = [t.split()[0] for t in kept if t.strip() and not t.startswith("-")]
    if head in ("run-s", "run-p", "npm-run-all", "npm-run-all2"):
        return args
    if head == "concurrently":
        return [a[4:] for a in args if a.startswith("npm:")]
    if head == "turbo":
        # task names come before the flags ("turbo run build --summarize true")
        first_flag = next((i for i, t in enumerate(toks[1:]) if t.startswith("-")), len(toks) - 1)
        args = [a for a in toks[1:first_flag + 1] if a != "run"]
        return [a.split("#")[-1] for a in args if "=" not in a and "/" not in a and not a.startswith("@")]
    if head == "lerna" and len(args) >= 2 and args[0] == "run":
        return [args[1]]
    if head == "nx":
        names = []
        for i, t in enumerate(toks):
            if t in ("-t", "--target", "--targets") and i + 1 < len(toks):
                names += toks[i + 1].split(",")
            elif t.startswith("--target=") or t.startswith("--targets="):
                names += t.split("=", 1)[1].split(",")
        if not names and args and args[0] == "run" and len(args) > 1:
            names.append(args[1].split(":")[-1])
        elif not names and args and args[0] not in ("run-many", "affected", "run"):
            names.append(args[0])
        return names
    return None


def resolve(segment):
    """Return (targets, scope, opaque). scope is root/sub/recursive."""
    toks = tokens_of(segment)
    if not toks:
        return [], "root", False
    head = tool_name(toks[0])
    scope = "root"

    if head in ("make", "just", "bash", "sh", "zsh") or head.startswith("./") or head.endswith(".sh"):
        return [], scope, True
    if head == "node":
        if "--test" in toks:
            return [("tool", "node --test")], scope, False
        return [], scope, any(t.endswith((".js", ".mjs", ".cjs", ".ts")) for t in toks[1:])
    if head == "corepack" and len(toks) > 1:
        toks = toks[1:]
        head = toks[0]
    if toks[0] in ("vp", "vite-plus") and len(toks) > 1 and toks[1] in ("run", "exec", "dlx"):
        # Vite+ "vp run <script>" / "vp exec <tool>" work like the pnpm versions
        toks = ["pnpm", *toks[1:]]
        head = "pnpm"

    if head in PACKAGE_MANAGERS:
        # pull pm flags out until we have the subcommand and the script/tool name.
        # flags can come before or after "run", like "pnpm run -C dir build"
        rest = []
        i = 1
        while i < len(toks):
            t = toks[i]
            wanted = 2 if rest and rest[0] in ("run", "run-script", "exec", "dlx", "x") else 1
            if len(rest) >= wanted:
                rest += toks[i:]
                break
            if t == "--":
                break
            if t in ("--filter", "-F", "--workspace", "-w", "-C", "--dir", "--cwd", "--prefix"):
                scope = "sub:" + (toks[i + 1] if i + 1 < len(toks) else "")
                i += 2
                continue
            if t.startswith(("--filter=", "--workspace=", "--dir=", "--cwd=", "--prefix=")):
                scope = "sub:" + t.split("=", 1)[1]
            elif t in ("-r", "--recursive", "--workspaces", "-ws"):
                scope = "recursive"
            elif not t.startswith(("-", "$")):
                rest.append(t)
            i += 1
        if head in ("npx", "pnpx", "bunx"):
            rest = leading_flags_off(toks[1:])
            if not rest:
                return [], scope, False
            return run_tool(rest), tool_scope(toks[1:], scope), False
        if not rest:
            return [], scope, False
        sub = rest[0]
        if head == "yarn" and sub == "workspace" and len(rest) > 2:
            name = rest[2] if rest[2] != "run" else rest[3] if len(rest) > 3 else ""
            return [("script", name)], "sub:" + rest[1], False
        if head == "yarn" and sub == "workspaces":
            names = [t for t in rest[1:] if not t.startswith("-") and t not in ("foreach", "run")]
            return [("script", names[-1])] if names else [], "recursive", False
        if sub in ("run", "run-script"):
            names = [t for t in rest[1:] if not t.startswith(("-", "$"))]
            return ([("script", names[0])] if names else []), scope, False
        if sub in ("exec", "dlx", "x"):
            names = leading_flags_off(rest[1:])
            return (run_tool(names) if names else []), tool_scope(rest[1:], scope), False
        if sub in ("bazel", "bazelisk"):
            return run_tool(rest), scope, False
        if sub in ("turbo", "nx", "lerna"):
            # "pnpm turbo build" runs turbo, not a script called turbo
            return run_tool(rest), runner_scope(rest), False
        if sub in ("run-s", "run-p", "npm-run-all"):
            return run_tool(rest), scope, False
        if sub == "t":
            sub = "test"
        if head == "bun" and sub == "test":
            return [("tool", "bun test")], scope, False
        if head == "bun" and sub == "build":
            return [("tool", "bun build")], scope, False
        if sub in PM_BUILTINS or sub.startswith(("-", ".", "/")):
            return [], scope, False
        return [("script", sub)], scope, False

    if head in ("turbo", "nx", "lerna"):
        return run_tool(toks), runner_scope(toks), False
    return run_tool(toks), scope, False


def leading_flags_off(toks):
    # "npx -y prettier --check ." -> ["prettier", "--check", "."]
    while toks and toks[0].startswith("-"):
        toks = toks[1:]
    return toks


def tool_scope(toks, scope):
    # flags stay in toks so a --filter after the runner is still seen
    first = next((i for i, t in enumerate(toks) if not t.startswith("-")), None)
    if first is not None and tool_name(toks[first]) in ("turbo", "nx", "lerna"):
        return runner_scope([tool_name(toks[first]), *toks[first + 1:]])
    return scope


def runner_scope(toks):
    # turbo / nx / lerna run a script in every package, unless they're filtered to some
    for i, t in enumerate(toks):
        for flag in ("--filter", "-F", "--projects", "-p", "--scope"):
            if t == flag and i + 1 < len(toks):
                return "sub:" + toks[i + 1]
            if t.startswith(flag + "="):
                return "sub:" + t.split("=", 1)[1]
    if toks[0] == "nx" and len(toks) > 1 and toks[1] == "run":
        return "sub:" + (toks[2].split(":")[0] if len(toks) > 2 else "")
    return "recursive"


def walk(text, scope="root"):
    """Resolve every command in a snippet, keeping track of cd into a folder.

    Yields (scope, kind, target, opaque, segment).
    """
    for seg in split_segments(text):
        m = re.match(r"^cd\s+(\S+)", seg)
        if m:
            if m.group(1) not in (".", "./", "EXPR", "$GITHUB_WORKSPACE"):
                scope = "sub:" + m.group(1)
            continue
        targets, seg_scope, op = resolve(seg)
        if seg_scope == "root":
            seg_scope = scope
        if op or not targets:
            yield seg_scope, None, None, op, seg
        for kind, target in targets:
            yield seg_scope, kind, target, False, seg


def run_tool(toks):
    name = tool_name(toks[0])
    if len(toks) > 1 and toks[1] in ("install", "init", "show-report", "codegen", "--version", "-v", "--help"):
        return []
    many = multi_script_runner([name, *toks[1:]])
    if many is not None:
        return [("script", s) for s in many if s]
    if name == "bazel":
        # bazel test / bazel build are checks, bazel run is usually a dev server
        return [("tool", "bazel " + toks[1])] if len(toks) > 1 and toks[1] in ("test", "build") else []
    if name == "biome" and len(toks) > 1 and toks[1] == "format":
        return [("tool", "biome format")]
    if name in ("vite", "next", "astro") and len(toks) > 1:
        # only "vite build"/"next build"/"astro check" are checks, not dev servers
        if toks[1] == "build":
            return [("tool", name)]
        if name == "astro" and toks[1] == "check":
            return [("tool", "astro check")]
        if name == "vite" and toks[1] == "check":
            # vp check runs Oxfmt and Oxlint together (viteplus.dev/guide/check)
            return [("tool", "vite fmt"), ("tool", "vite lint")]
        if name == "vite" and toks[1] in ("test", "lint", "fmt"):
            return [("tool", "vite " + toks[1])]
        return []
    if name in ("vite", "next", "astro"):
        return []
    if name in KNOWN_TOOLS:
        return [("tool", name)]
    return []


def expand_scripts(name, scripts, seen=None):
    """Follow a root package.json script through everything it calls.

    Returns a dict with the root scripts reached, package-level scripts reached
    (as "scope|name"), tools reached, and whether something couldn't be followed.
    """
    out = {"names": set(), "pkg": set(), "tools": set(), "opaque": False}
    seen = set() if seen is None else seen
    if name in seen:
        return out
    seen.add(name)
    out["names"].add(name)
    # npm style pre/post hooks
    for hook in (f"pre{name}", name, f"post{name}"):
        body = scripts.get(hook)
        if not isinstance(body, str):
            continue
        for scope, kind, target, op, _ in walk(body):
            if op:
                out["opaque"] = True
            if kind is None:
                continue
            kind, target = as_target(kind, target, scripts)
            if scope != "root":
                # handing off to a package script, we don't have its body
                out["pkg"].add(f"{scope}|{target}")
                out["opaque"] = True
            elif kind == "tool":
                out["tools"].add(target)
            else:
                # run-p lint:* style globs
                names = [s for s in scripts if s.startswith(target[:-1])] if target.endswith("*") else [target]
                for n in names:
                    if n not in scripts:
                        out["opaque"] = True
                        continue
                    inner = expand_scripts(n, scripts, seen)
                    for key in ("names", "pkg", "tools"):
                        out[key] |= inner[key]
                    out["opaque"] = out["opaque"] or inner["opaque"]
    return out


def trivial_if(cond, repo=""):
    # True when the condition can't skip the check on a normal PR to the upstream repo
    if cond is None:
        return True
    text = re.sub(r"\s+", " ", str(cond)).strip()
    text = re.sub(r"^\$\{\{(.*)\}\}$", r"\1", text).strip()
    if TRIVIAL_IF.match(text):
        return True
    if "||" in text:
        # one always-true branch is enough, only for flat expressions
        return "(" not in text and any(always_on_pr(part, repo) for part in text.split("||"))
    return all(always_on_pr(part, repo) for part in text.split("&&"))


def always_on_pr(part, repo):
    part = part.strip()
    while part.startswith("(") and part.endswith(")"):
        part = part[1:-1].strip()
    owner = repo.split("/")[0].lower()
    if re.fullmatch(r"(always|success)\(\)|!\s*cancelled\(\)", part):
        return True
    m = re.fullmatch(r"github\.event_name\s*(==|!=)\s*'([\w-]+)'", part)
    if m:
        return (m.group(1) == "==") == (m.group(2) == "pull_request")
    m = re.fullmatch(r"github\.(repository|repository_owner)\s*==\s*'([^']+)'", part)
    if m:
        return m.group(2).lower() == (repo.lower() if m.group(1) == "repository" else owner)
    return False


def as_target(kind, name, scripts):
    # "pnpm prettier" with no prettier script just runs the prettier binary
    if kind == "script" and name not in scripts and name in KNOWN_TOOLS:
        return "tool", name
    return kind, name
