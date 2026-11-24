#### SER541: Experimentation
#### Do Agent Instructions Match CI Checks?
#### Charith Kutikuppala
#### November 24, 2026


## Explainable Records
### Record 1
**Raw Data:**
```
repo,target,category,kind,n_pr_run_steps,n_pr_workflows,n_scripts,instr_lines,status,matched
statelyai/xstate,typecheck,typecheck,script,8,1,21,14,matched,1
```

**Prediction Explanation:** The model predicts matched, with a 0.824 chance. xstate is in the test set, so the model never saw it. Its AGENTS.md is only 14 lines, and under "PR instructions" it says "Run `pnpm typecheck` to make sure that there are no type errors." A file that short has no room for one-off commands, so what it lists are the project's main checks (tests, lint, format, typecheck). Those are the checks a maintainer would wire into CI first, even when the CI is small. That's what happened here. The single PR workflow, `nodejs.yml`, runs on PRs into every branch, and its `build` job uses the local `ci-checks` action, which runs `pnpm build`, `pnpm lint`, `pnpm format:check`, `pnpm typecheck` and `pnpm test` (plus svelte-check and knip) with no `if:` and no continue-on-error. In package.json `typecheck` is just `tsc`, so the documented type check runs on every PR and matched is the right answer. The tree gets there through a short instruction file (under 191 lines), 21 root scripts and a small CI (8 run steps). Its leaf holds 34 training requirements from axios, react-spring, openstatus and marked, and 82% of them are matched. Those are also projects with short instruction files and modest CI where the documented scripts are the ones CI calls.

### Record 2
**Raw Data:**
```
repo,target,category,kind,n_pr_run_steps,n_pr_workflows,n_scripts,instr_lines,status,matched
mui/material-ui,test:unit,test,script,12,5,66,273,unresolved,0
```

**Prediction Explanation:** The model predicts not matched, with a 0.189 chance of matched. mui is also in the test set. Its AGENTS.md is 273 lines and documents a long list of commands, including narrow ones like `pnpm test:unit ComponentName` and `pnpm test:regressions:run` for one slug. Its PR CI is small, only 12 run steps across 5 workflows, and those steps install, run `pnpm release:build` and `pnpm docs:build`, and do some release and setup work. None of them runs vitest, which is what `test:unit` runs (`cross-env TZ=UTC vitest`). The two documented commands that are matched are exactly the two builds. So the unit tests the instruction file asks for aren't run by any GitHub Actions PR workflow, and not matched is right. It's labeled unresolved instead of missing only because one workflow uses an external action the files can't show. That's the case the tree learned: a long instruction file (over 190 lines) with a small CI (at most 49 run steps) lands in a leaf of 37 training requirements from nx, bun, cypress, modelcontextprotocol/servers and outline, and only 19% of them are matched. A long file lists more than a small CI can cover.

## Interesting Features
### Feature A
**Feature:** n_pr_run_steps, the number of `run:` steps in the repo's pull request workflows

**Justification:** Every documented check that's matched needs a CI step that runs it. A CI with only a handful of steps can't run many of the checks an instruction file lists, so more run steps should give the documented checks more room to show up in CI.

### Feature B
**Feature:** n_scripts, the number of scripts in the root package.json

**Justification:** Documented commands almost always go through package.json scripts. Repos with many scripts tend to have narrow variants (`test:e2e`, `test:unit`, per-package builds) that instruction files mention for situational use, while CI calls the main script or a different variant. So more scripts should make a documented command less likely to be the exact one CI runs.

### Feature C
**Feature:** instr_lines, the number of lines in the AGENTS.md or CLAUDE.md text

**Justification:** A short instruction file only has room for the main checks. A long one also lists situational commands, like running one test file, one package, or a manual verification step, and CI isn't built to run those. So longer instruction files should lower the chance that a documented command is matched.

## Experiments 
### Varying A
**Prediction Trend Seen:** I started from a typical input (the training medians: 55 run steps, 35 scripts, 176 instruction lines) and moved each feature through its 10th, 25th, 50th, 75th and 90th training percentiles. I also applied each change to every training requirement and averaged the predictions, so the trend doesn't depend on one made-up input. For A at 13, 27, 55, 137 and 277 run steps, the average chance of matched is 0.445, 0.526, 0.601, 0.572 and 0.404. It rises from a tiny CI to a medium one, then falls back for the biggest CIs. The single input only shows the first part (0.407 at 13 steps, then 0.750 from 27 steps up). The low end fits the idea that a small CI can't run much. The drop at the top is the more interesting part. The 13 repos in the dataset with more than 206 run steps (where the tree splits off the biggest CIs) have 60 of their 94 requirements unresolved, mostly because CI runs a narrower or package-level version (36) or the documented command itself is package-level (12). In these big monorepos, a large CI means checks run per package, not the documented root command, so more run steps stops helping.

### Varying B
**Prediction Trend Seen:** For B at 11, 21, 35, 60 and 90 scripts, the average chance of matched is 0.847, 0.552, 0.496, 0.457 and 0.686, and the single input gives 0.792, 0.655, 0.750, 0.593 and 0.906. Going from about 11 scripts to 60 lowers the chance. The tree's strongest matched region is 11 to 18 scripts, where projects like jsdom, nodemailer and highlight.js document a few main scripts and CI runs those same scripts. The rise again at 90 scripts comes from one branch learned from 7 repos (including prisma, grafana and mantine) that have more than 61 scripts but instruction files under 191 lines, and most of their documented checks are matched. So in the model, many scripts on their own don't lower the chance when the instruction file stays short. B is the feature the tree leans on most (importance 0.510).

### Varying A and B together
**Prediction Trend Seen:** Raising both together (13 steps and 11 scripts up to 277 steps and 90 scripts) gives an average of 1.000, 0.537, 0.610, 0.521 and 0.515. The single input gives 1.000, 0.824, 0.750, 0.593 and 0.864. The low end shows a change that isn't there when A or B moves alone. A small CI alone lowers the chance (0.445) and few scripts alone raises it (0.847), but both small together gives 1.000, higher than either. That's a pure leaf of 29 training requirements from 5 small projects (angular-cli, h3, highlight.js, jsdom and nodemailer), all matched. A small CI is only a problem when there's a lot to check. A small project with a few scripts documents those scripts, and a small CI runs exactly those. At the top end (277 steps, 90 scripts) the 0.515 average sits between A alone (0.404) and B alone (0.686).

### Varying A and B inversely
**Prediction Trend Seen:** Raising A while lowering B (13 steps with 90 scripts up to 277 steps with 11 scripts) gives an average of 0.582, 0.438, 0.610, 0.563 and 0.792. The single input gives 0.906, 0.593, 0.750, 0.655 and 0.792. The highest point is a big CI with few scripts, where both features push toward matched. A small CI with many scripts (0.582) isn't as low as a small CI alone (0.445), which again shows the model treating the script count as the main signal and the CI size as secondary.

### Varying C
**Prediction Trend Seen:** For C at 75, 125, 176, 288 and 485 lines, the average chance of matched is 0.576, 0.684, 0.684, 0.435 and 0.444. The single input gives 0.306, 0.750, 0.750, 0.733 and 0.733. The average drops once instruction files pass about 190 lines, which is where the tree makes its split. That matches the data. Requirements from files over 190 lines are 48.5% unresolved, against 36.7% for shorter files, and more of them are package-level commands (33 against 20). Longer files also document more requirements per repo (Spearman 0.34). The single input's low value at 75 lines comes from a branch where short files combine with more than 49 run steps, so it only shows up for some inputs and the average barely moves.

### Varying B and C together
**Prediction Trend Seen:** Raising both together (11 scripts and 75 lines up to 90 scripts and 485 lines) gives an average of 0.847, 0.713, 0.670, 0.415 and 0.426, and the single input gives 0.792, 0.655, 0.750, 0.733 and 0.733. The average falls steadily as both grow. At the top it's close to C alone (0.444) and lower than B alone (0.686), so in this direction the long instruction file outweighs the rebound B showed at 90 scripts.

### Varying B and C inversely
**Prediction Trend Seen:** Raising B while lowering C (11 scripts with 485 lines up to 90 scripts with 75 lines) gives an average of 0.847, 0.301, 0.670, 0.546 and 0.890. The single input gives 0.792, 0.435, 0.750, 0.593 and 0.906. This shows a change not present when C moves alone. With about 11 scripts, a 485-line instruction file doesn't lower the chance at all (0.847, the same as B alone), even though 485 lines alone gives 0.444. The tree never splits on instruction length in the 11 to 18 script region. But 21 scripts with 288 lines drops to 0.301, below B alone (0.552) and C alone (0.435). So a long instruction file only hurts once the repo has more than about 18 scripts, which fits a long file listing script variants that a small project doesn't have.

### Varying A and C together
**Prediction Trend Seen:** Raising both together (13 steps and 75 lines up to 277 steps and 485 lines) gives an average of 0.606, 0.752, 0.711, 0.540 and 0.167, and the single input gives 0.407, 0.750, 0.750, 0.586 and 0.091. The top end is the lowest prediction in all the experiments, well below A alone (0.404) or C alone (0.444). It comes from leaves where files are over 190 lines and CI has more than 206 run steps, learned from repos like pnpm, n8n, next.js and electron. Big monorepos with long instruction files document package-level and narrow commands, while their CI runs checks per package. Neither feature produces a drop this big alone.

### Varying A and C inversely
**Prediction Trend Seen:** Raising A while lowering C (13 steps with 485 lines up to 277 steps with 75 lines) gives an average of 0.266, 0.266, 0.711, 0.700 and 0.509, and the single input gives 0.189, 0.189, 0.750, 0.750 and 0.306. A small CI with a long instruction file is low, below A alone (0.445) or C alone (0.444), because a long list of documented checks meets a CI with very few steps. That's the same leaf as Record 2. Together with the previous experiment, this shows something that doesn't appear when A moves alone. With a 485-line instruction file, both the smallest CI (0.266 at 13 steps) and the biggest (0.167 at 277 steps) predict far lower than either end does with A alone (0.445 and 0.404). So a long instruction file is the condition under which CI size at either extreme hurts.
