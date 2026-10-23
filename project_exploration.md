#### SER541: Exploratory Data Munging and Visualization
#### Do Agent Instructions Match CI Checks?
#### Anonymous
#### October 23, 2026

## Basic Questions
**Dataset Author(s):** Anonymous (I collected and built this dataset for the project). The files it's built from were written by the maintainers of each repository. Every repository and the exact commit I took files from are listed in `data_original/selection_log.csv`.

**Dataset Construction Date:** October 22, 2026. Every snapshot was taken that day, and the latest commit in each eligible repository is between May 15, 2026 and October 22, 2026, so all of the data comes from 2026.

**Dataset Record Count:** I screened 308 candidate repositories (`candidates.txt`) and 138 of them met the selection criteria. From those I saved 3,304 raw files. The processed data has three levels. `repos.csv` has 138 rows (one per repository), `requirements.csv` has 775 rows (one per documented validation requirement), and `ci_steps.csv` has 16,121 rows (one per step in a pull request workflow).

**Dataset Field Meanings:**

`data_original/selection_log.csv` has one row per candidate repository.

| Field | Meaning |
|---|---|
| repo | GitHub owner/name |
| sha | commit the snapshot was taken from |
| commit_date | date of that commit |
| snapshot_date | date the snapshot was taken |
| instruction_files | which root instruction files exist (AGENTS.md, CLAUDE.md) |
| claude_is_link | whether CLAUDE.md is a symlink |
| n_workflows / n_pr_workflows | workflow files, and how many are triggered by pull requests |
| eligible | met all selection criteria |
| reason | why a repo was left out |

`data_original/repos/<owner>__<repo>/` holds the raw files for each eligible repo: package.json, AGENTS.md and/or CLAUDE.md, every workflow file (in `workflows/`), and any local composite actions (in `actions/`).

`data_original/file_hashes.csv` has one row per raw file.

| Field | Meaning |
|---|---|
| repo, sha | repository and commit the file came from |
| file | where the file is saved in this project |
| source_path | path of the file in the repository (for a symlinked instruction file, the file it points to) |
| url | raw download URL for that file at that commit |
| md5 | MD5 of the saved file |

`data_processed/requirements.csv` has one row per documented validation requirement.

| Field | Meaning |
|---|---|
| repo | repository |
| kind | `script` (a package.json script) or `tool` (a tool run directly, like `tsc`) |
| target | script or tool name |
| category | test, lint, typecheck, format, build, or combined (one script that runs several kinds) |
| scope, scope_dir | root, sub (runs inside one package, with the package or folder in scope_dir), or recursive (runs in every package) |
| source_file | instruction file it came from |
| example | the command as it's written in the instruction file |
| in_root_scripts | whether the script exists in the root package.json |
| status | matched, missing, or unresolved |
| match_type | script (CI runs the same script), variant (CI runs its check or fix mode, like `format:check` for `format`), tool (CI runs the same tool), or parts (CI covers every part the script runs) |
| n_matching_steps | CI steps that run it |
| conditional | some part only runs in steps with an `if:` that can skip it, or in a workflow with a paths filter |
| allow_failure | some part only runs in steps with continue-on-error |
| path_filtered | some part only runs in workflows with a `paths` or `paths-ignore` filter on the PR trigger |
| branch_filtered | some part only runs in workflows with a `branches` or `branches-ignore` filter on the PR trigger |
| soft | some part has no matching CI step without a job or step condition, a paths filter, or continue-on-error (branch filters are recorded separately) |
| unresolved_reason | why an unmatched requirement couldn't be called missing |

`data_processed/repos.csv` has one row per repository.

| Field | Meaning |
|---|---|
| repo, sha | repository and snapshot commit |
| instr_file | AGENTS.md, CLAUDE.md, or both |
| instr_lines | lines of instruction text |
| pkg_manager | package manager from package.json, or the one CI uses most |
| n_scripts | scripts in the root package.json |
| n_pr_workflows | PR-triggered workflow files |
| n_pr_run_steps | `run:` steps in those workflows (including called workflows and local actions) |
| n_requirements, n_matched, n_missing, n_unresolved | counts from requirements.csv |
| match_rate | n_matched / n_requirements (empty when there are no requirements) |
| soft_rate | share of matched requirements that are soft (empty when nothing matched) |

`data_processed/ci_steps.csv` has one row per CI step: workflow, job, step index, the `run:` text, the root scripts and tools it reaches (scripts, tools), what it runs inside packages (pkg_scripts, pkg_tools), calls it can't follow labeled by the kind of check they look like (opaque_cats), and the conditional, allow_failure, path_filtered and branch_filtered flags.

**Dataset File Hash(es):** The data was collected with `wf_datagen.py` from `https://github.com/<owner>/<repo>`, not downloaded as one file, so there are 3,304 source files and each one has its own URL and MD5 in `data_original/file_hashes.csv`. Every URL is pinned to the exact commit, so the file it serves can't change. Any row can be checked, for example `curl -sL <url> | md5sum` should print the same hash as the md5 column and as `md5sum <file>`. Two examples:

| File | URL | MD5 |
|---|---|---|
| data_original/repos/netlify__cli/CLAUDE.md | https://raw.githubusercontent.com/netlify/cli/2101508e1dc4a46b7db3efd6c1dcf8ceb443648f/CLAUDE.md | d7ef9ee994a4ae0d03ff49ec4b8278bb |
| data_original/repos/documenso__documenso/AGENTS.md | https://raw.githubusercontent.com/documenso/documenso/8707e33c124e4b1a68dde92d5e05178c9aabd0be/AGENTS.md | 966eb52305092e41306997c7edf3d7ef |

The repo has a `.gitattributes` that tells git not to touch line endings in `data_original/`, so the hashes stay the same after a checkout on Windows too.

## Interpretable Records
### Record 1
**Raw Data:**
```
repo,kind,target,category,scope,scope_dir,source_file,example,in_root_scripts,status,match_type,n_matching_steps,conditional,allow_failure,path_filtered,branch_filtered,soft,unresolved_reason
netlify/cli,script,typecheck,typecheck,root,,CLAUDE.md,npm run typecheck,True,matched,script,1,False,False,False,True,False,
```

**Interpretation:** The CLAUDE.md in netlify/cli lists `npm run typecheck`, which it describes as running TypeScript type checking. In package.json that script runs the TypeScript compiler (`node ./node_modules/typescript-native/bin/tsc`). The repo's `typecheck.yml` workflow runs `npm run typecheck` with no `if:` and no continue-on-error, so it's matched and not soft. Its PR trigger does have a branch filter (`'**'` and `'!release-please--**'`), so it runs for pull requests into every branch except release-please ones, and that's what branch_filtered = True records. That's reasonable. The documented check really is set up in CI, just not for release-please PRs.

### Record 2
**Raw Data:**
```
repo,kind,target,category,scope,scope_dir,source_file,example,in_root_scripts,status,match_type,n_matching_steps,conditional,allow_failure,path_filtered,branch_filtered,soft,unresolved_reason
documenso/documenso,script,lint,lint,root,,AGENTS.md,npm run lint,True,missing,,0,,,,,,
```

**Interpretation:** documenso's AGENTS.md tells the agent to run `npm run lint`, which runs `biome check .`. None of its PR workflows run lint or Biome, none call an external workflow, no package-level lint runs, and the only parts that can't be followed are package builds and the e2e test run (`npm run ci` is `turbo run build` plus `turbo run test:e2e`). That's why it's missing and not unresolved. It's reasonable for what the data means, since their PR workflows build the app and run end-to-end tests. Lint might just be expected locally, but the files alone can't tell us that.

## Background Domain Knowledge
Coding agents now work directly inside software repositories. They read the code, make changes, and open pull requests. To steer them, maintainers have started adding instruction files to the repo root. AGENTS.md describes itself as "a simple, open format for guiding coding agents" [1]. It's plain Markdown with no required fields, and it's meant to sit next to the README rather than replace it. The README stays focused on human contributors, while AGENTS.md holds the extra detail an agent needs, like build steps, test commands and code style [1]. CLAUDE.md plays the same role for Claude Code, and earlier work has looked at what these manifests usually contain [4].

The part that matters for this project is validation. The AGENTS.md examples tell the agent to run commands like `pnpm test` and `pnpm lint` before committing, and the FAQ says that if you list testing commands, the agent will try to run them and fix failures before it finishes [1]. So these files are really a checklist that the project expects every change to pass.

In JavaScript and TypeScript projects, those commands almost never call a tool directly. They go through the `scripts` section of package.json. `npm run <stage>` executes a script, matching pre and post scripts run along with it (so `npm test` runs `pretest`, `test` and `posttest`), and binaries installed in node_modules/.bin are put on the PATH while the script runs [3]. That means a short command like `pnpm lint` can hide ESLint, Prettier and a type check all at once. Two repos can use the same script name for very different checks, and two different names can end up running the same tool. Comparing command names alone doesn't tell you much.

The other side is continuous integration. A GitHub Actions workflow uses the `on` key to say which events trigger it, and a workflow that lists `pull_request` runs when someone opens or updates a PR [2]. It doesn't always run in full, though. Path filters can skip the whole workflow when only certain files changed, and an `if` condition on a job or step can stop it from running unless the condition is met [2]. A step can also set `continue-on-error`, which "prevents a job from failing when a step fails" [2]. So a check can technically be in CI and still not block a bad PR.

Put together, there are two separate places where a project says what "valid" means. The instruction file tells the agent what to run. The PR workflow decides what actually gets checked before merge. Prior work has studied the first one, and how adding instruction files relates to agent-authored pull requests [5], but not whether the two line up. If an instruction file says to run the type checker and no PR workflow runs it, an agent that skips that step won't get caught by CI. A mismatch isn't automatically a mistake, though. Some checks are meant to run only locally, or only when certain files change, and that's a choice the maintainers made on purpose.

[1] AGENTS.md. https://agents.md/

[2] GitHub Docs, "Workflow syntax for GitHub Actions." https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax

[3] npm Docs, "scripts." https://docs.npmjs.com/cli/v11/using-npm/scripts/

[4] Chatlatanagulchai et al. (2025). "On the Use of Agentic Coding Manifests: An Empirical Study of Claude Code." PROFES, pp. 543–551. https://doi.org/10.1007/978-3-032-12089-2_40

[5] Arabat and Sayagh (2026). "Toward Instructions-as-Code: Understanding the Impact of Instruction Files on Agentic Pull Requests." MSR, pp. 969–973. https://doi.org/10.1145/3793302.3793601

## Dataset Generality
The population this sample is meant to describe is established, public JavaScript and TypeScript projects that have adopted agent instruction files and run PR checks on GitHub Actions. I started from 308 well-known repositories and kept every one that met the criteria, which gave 138. They come from many parts of the ecosystem: frameworks (Next.js, Svelte, Angular), build tools and linters (Rollup, oxc, ESLint), test runners (Vitest, Playwright), UI libraries, backend frameworks, full applications (Grafana, n8n, cal.com), and agent tools themselves.

The features cover a wide range inside that population. CI size goes from a single `run:` step to 1,403, so both small libraries and huge monorepos are in it. Documented requirements go from 0 to 30 per repo, and 35 repos document none at all. match_rate covers the whole range from 0 to 1, with 25 repos fully matched and 16 with nothing matched. All five validation categories show up, along with pnpm, npm, yarn and bun projects and all three instruction file setups (67 AGENTS.md only, 12 CLAUDE.md only, 59 both).

There's a limit I should be upfront about. The candidates are popular, well-maintained projects, not a random sample of GitHub. So the results describe established open-source projects. They shouldn't be read as describing small or personal repos, which aren't in the sample.

## Data Transformations
### Transformation 1
**Description:** Repository screening. `wf_datagen.py` fetches the latest commit of each candidate with git and keeps it only if it has a 2026 commit, a root package.json, a root AGENTS.md or CLAUDE.md, and at least one workflow triggered by `pull_request` or `pull_request_target`. Renamed repos that redirect to the same commit are dropped as duplicates (facebook/jest is the same repo as jestjs/jest). Only package.json, the instruction files, the workflow files and local composite actions are copied. They're copied byte for byte from git, and a symlinked instruction file is saved with the content of the file it points to.

**Soundness Justification:** This only applies the selection criteria from the proposal. Nothing inside a kept file is changed, and every excluded repo is still listed in `selection_log.csv` with the reason, so nothing disappears silently. Keeping a duplicate would count one project twice.

### Transformation 2
**Description:** Instruction text deduplication. 59 repos have both AGENTS.md and CLAUDE.md. When the two files have identical text (often CLAUDE.md is just a symlink), I only read it once. When they differ, I read both.

**Soundness Justification:** Reading the same text twice would only create duplicate requirements. Different files are both kept, so no instruction is lost.

### Transformation 3
**Description:** Command extraction. Commands are taken only from code in the instruction files, meaning fenced code blocks and inline code spans. Each snippet is split into simple commands on newlines, `&&`, `||`, `;` and `|`, and a `cd <folder>` moves the following commands into that folder. Prompt markers, environment assignments (`CI=true`), wrappers like `cross-env`, and comments are removed. An inline span that's just a single tool name, like `vitest` in a sentence, is treated as a mention and skipped.

**Soundness Justification:** Commands in these files are written as code. Plain prose that mentions a tool isn't an instruction to run it. To check that nothing was missed, I listed every package manager command found anywhere in the text (prose included) for the 35 repos with no extracted requirements (`validation/zero_requirement_repos.csv`). 25 have none at all, and the other 10 only have install, release, changelog, dev-server or project-info commands, plus one dependency security audit, none of which is a test, lint, typecheck, format or build check. Splitting on shell operators doesn't change what runs, it just separates commands that were chained.

### Transformation 4
**Description:** Command normalization. Each command becomes a target, either a package.json script or a directly run tool. `npm run test`, `npm test`, `npm t`, `pnpm test`, `yarn test` and `vp run test` all become script `test`. File arguments and flags are dropped from the documented command (`pnpm test path/a.ts` is still script `test`). Package manager flags like `--filter`, `-C`, `--workspace` and `-r`, a workflow `working-directory`, and runners like `turbo run`, `nx run-many -t`, `run-p` and `lerna run` set the scope to sub (with the package or folder) or recursive. `pnpm <name>` with no script of that name becomes the tool `<name>`, because that's what pnpm does. Requirements are then deduplicated per repo by target and scope, and a package-level copy is dropped when the same command is also documented for the root.

**Soundness Justification:** These forms run the same script, so merging them doesn't change meaning. Without dedup, a repo that mentions `pnpm test` five times would count five times. Scope is kept, so a command for one package is never treated like the root command.

### Transformation 5
**Description:** Category labels. Each target gets one category (test, lint, typecheck, format, build) from its name, or from what its script body runs when the name doesn't say (`check`, `ci`, `validate`). If the body runs several kinds of checks, it gets `combined`. Dev servers, setup and release scripts (`dev`, `start`, `prepare`, `release`, etc.) aren't validation, so they're dropped even if they call a build. Tool-setup commands like `playwright install` are dropped too.

**Soundness Justification:** The rules are fixed keyword rules, not a model, so they give the same answer every time. Dropping non-validation commands keeps the study on what the proposal asks about. The dropped commands are still in the raw files.

### Transformation 6
**Description:** Workflow parsing. YAML isn't in the Python standard library and PyYAML isn't on the allowed package list, so `wf_dataprocessing_yaml.py` reads the subset of YAML that workflows use: maps, lists, block scalars, flow lists and maps, quoted strings and anchors.

**Soundness Justification:** I compared its output with PyYAML on all 2,969 workflow and action files in the snapshot. That was a one-off check outside the workflow, and PyYAML isn't used anywhere in the project code. With whitespace inside commands ignored, triggers and their filters, jobs, steps, `run`, `uses`, `if` and `continue-on-error` came out the same in every file. The 7 files with any difference only differ inside with: or env: values, where PyYAML converts things like dates and yes/no. I checked that none of these values ends up in a run: command the study reads. The two in next.js are only used inside if: conditions, which count as conditional whatever the value is.

### Transformation 7
**Description:** Matching requirements to CI. For each PR-triggered workflow, I collect every step, following local reusable workflows, local composite actions (`./` or `$/` paths), `parallel:` step groups, and inputs passed into a reusable workflow that get used as the `run:` command. Each `run:` command is resolved to the root scripts and tools it runs (following package.json scripts, pre and post hooks and nested calls) and, separately, to what it runs inside packages. A CI command that names a single source file (like `npm test -- test/one.test.ts`) is treated as a narrower run, not the full check. A root requirement is matched if CI runs the same root script, its check or fix mode (`format:check` for `format`, `lint` for `lint:fix`), the same tool, or every part the script runs (each root script, package hand-off and check tool it calls). A package-level requirement only matches CI running the same script in the same package. Anything else is unresolved when CI runs a narrower or package-level version, when the script runs code that can't be followed, when the script isn't in the root package.json, or when CI has a step that can't be seen into (an external reusable workflow, a shell script, make or a node file that looks like a check). Only what's left is missing.

**Soundness Justification:** Following scripts down to what they run is what the proposal set out to do, because names alone don't line up across repos. Keeping package scope and narrower runs out of the match means a matched requirement really is run by CI at the same level, and the unresolved status keeps unclear cases out of the missing count. A match means the same commands run in CI. It doesn't prove they get the same file arguments. I ran small made-up repos through the code for each of these rules (`validation/matching_cases.txt`). After the rules were final, I drew a random sample of 5 requirements per status (pandas `sample(5, random_state=23)` within each status) and checked all 15 against the raw files. I agreed with all 15 (`validation/manual_check.csv`). The scope is GitHub Actions only, so a check that only runs on another CI service is counted as missing here.

### Transformation 8
**Description:** Soft check flags. A step is conditional if its job or step has an `if:` that can skip it on a normal PR, or if the workflow's PR trigger has a `paths` or `paths-ignore` filter. Conditions that are always true on a PR to the main repo (`always()`, `!cancelled()`, `github.event_name == 'pull_request'`, `github.repository == '<this repo>'`) don't count. A step allows failure if `continue-on-error` is set on the step or job. For each part of a matched requirement, I look at every CI step that runs it, and the requirement is soft if any part only runs in conditional or allowed-to-fail steps. Branch filters on the PR trigger (`branches`, `branches-ignore`) are recorded separately as branch_filtered and don't count as soft.

**Soundness Justification:** Counting `always()` or a same-repo check as a condition would make checks look softer than they are. Checking each part separately means a combined check isn't called hard just because one of its pieces is. Branch filters are kept apart because most of them just limit CI to PRs into the main branches (136 of the 422 matched requirements have one), and counting them would blur what soft means. Soft only describes how the workflow file is written. It doesn't say whether GitHub requires the check before merging, since branch protection settings aren't in the repository files.

### Transformation 9
**Description:** Repo-level aggregation. requirements.csv is grouped by repo to get the counts, match_rate and soft_rate. match_rate counts unresolved requirements in the denominator, so it's the share confirmed as matched. match_rate is left empty for the 35 repos with no requirements, and soft_rate is left empty for repos with nothing matched.

**Soundness Justification:** 0 out of 0 isn't 0%. Filling those with 0 would add fake low values to the match_rate and soft_rate distributions. The repos stay in the data for the other features, and the plots and stats just leave out the empty values. Keeping unresolved in the denominator means match_rate never claims more than the files show.

### Transformation 10
**Description:** Outliers. I didn't remove any. A few repos have very large CI (electron at 1,403 run steps, next.js at 1,042, n8n at 992), so plots that use n_pr_run_steps put it on a log scale (symlog, so small values still show).

**Soundness Justification:** Those repos are real, huge monorepos, not bad data, and they're the kind of project the study should cover. Dropping them would hide the large end of the sample. The log scale only changes how the axis is drawn, the values in the data files stay the same. For the same reason, the whole-number features (n_requirements and n_pr_run_steps) get a small random jitter of at most 0.25 in the scatter plots so stacked points can be seen. It uses a fixed seed, the axes say "jittered", and the statistics and correlations are computed on the real values.

## Visualizations
### Visual 1
![Documented requirements by category](visuals/hist_category.png)

**Analysis:** Tests are the most documented kind of check by a lot, with 305 of 775 requirements, and typecheck is the least common single category at 74. Repos tend to list several test commands (unit, e2e, browser), with a median of 3 test requirements per repo that has any, against 2 for lint and 1 for typecheck.

### Visual 2
![Requirement status by validation category](visuals/status_by_category.png)

**Analysis:** Missing is small in every category (at most 7%, for lint), while unresolved is large, especially for test (51%) and build (46%). Most of those test and build cases are unresolved because CI runs a package-level or narrower version of the command, which fits monorepos running tests per package. So the main gap this chart shows is about what can be confirmed from the files, not checks that are clearly absent.

### Visual 3
![n_requirements vs match_rate](visuals/scatter_n_requirements_vs_match_rate.png)

**Analysis:** Repos that document more requirements don't line up with CI any better or worse (Pearson -0.05, Spearman -0.16). With one to four requirements the rate moves in big steps, and 25 of those 31 repos sit at exactly 0 or 1. The 26 repos that document ten or more spread out more, with a median of 0.57 and half of them between 0.41 and 0.81.

### Visual 4
![soft_rate vs n_pr_run_steps](visuals/scatter_soft_rate_vs_n_pr_run_steps.png)

**Analysis:** soft_rate bunches up at the ends, with 29 of 87 repos at 0 and 27 at 1. That could mean repos tend to gate all their checks the same way, like behind one change-detection job, but the plot alone doesn't show the cause. Repos with bigger CI lean a bit softer (Spearman 0.32).

### Visual 5
![match_rate vs n_pr_run_steps](visuals/scatter_match_rate_vs_n_pr_run_steps.png)

**Analysis:** There's almost no link between how big CI is and how much of the instruction file is confirmed in it (Spearman -0.09). 16 repos sit at match_rate 0, but 11 of them have nothing missing, only unresolved requirements, like electron with 1,403 run steps where all 4 documented checks go through scripts that can't be followed.

### Visual 6
![match_rate vs soft_rate](visuals/scatter_match_rate_vs_soft_rate.png)

**Analysis:** There's a weak negative relationship (Pearson -0.29, Spearman -0.27), so repos where more documented checks are confirmed in CI tend to have fewer of them gated. Several repos with low match_rate have soft_rate 1, meaning the few checks that do match are all conditional or allowed to fail.

### Visual 7
![n_requirements vs n_pr_run_steps](visuals/scatter_n_requirements_vs_n_pr_run_steps.png)

**Analysis:** How many checks a repo documents has basically nothing to do with how big its CI is (Pearson 0.10, Spearman 0.09). The 35 repos with no extracted validation requirements still have CI anywhere from 5 to 866 run steps, so documenting no validation commands doesn’t mean a small CI.

### Visual 8
![n_requirements vs soft_rate](visuals/scatter_n_requirements_vs_soft_rate.png)

**Analysis:** There’s little observed correlation between soft_rate and how many requirements a repo documents (Pearson -0.04, Spearman 0.04). Both ends, 0 and 1, show up across most requirement counts up to about 14.
