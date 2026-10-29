#### SER541: Project Proposal
#### Do Agent Instructions Match CI Checks?
#### Anonymous
#### October 28, 2026

Keywords: Coding-agent instructions; GitHub Actions; Software validation

Description: Developers use files such as AGENTS.md and CLAUDE.md to tell coding agents how to work on a project. These instructions often ask agents to run tests, check formatting, or verify types before submitting changes. I want to investigate whether the project's GitHub Actions workflows include corresponding checks for pull requests.

I will study JavaScript and TypeScript repositories and ask two questions: Which documented validation requirements have matching CI checks? How often are those checks conditional or allowed to fail? Matching will involve following commands into package.json scripts and referenced workflows, rather than comparing command names alone. I will use Python to calculate the proportion of documented requirements matched by CI in each repository, compare validation categories, and visualize the results.

Research Objectives:

- RO1: To describe the trends within documented validation requirements and their matching pull-request CI checks.
- RO2: To predict the label of a documented validation requirement as matched or not in pull-request CI.
- RO3: To defend the model for performing the prediction in RO2.
- RO4: To evaluate causal relationships implied by the RO2 model.

Preregistration: One row per documented requirement (requirements.csv joined with repos.csv). Inputs: category, kind, n_pr_run_steps, n_pr_workflows, n_scripts, instr_lines. Target: whether status is matched.

A (n_pr_run_steps): More run steps should raise the chance of a match, since a bigger CI can run more documented checks.

B (n_scripts): More root scripts should lower it, since such repos document narrow variants like test:e2e that CI doesn't call directly.

C (instr_lines): Longer instruction files should lower it, since they list situational commands, like running one test file.

A-B: Raising both should leave the prediction about the same, since the extra CI may run those variants.

B-C: Raising both should lower the prediction the most, since both point to many narrow commands.

A-C: Raising both should lower it less than raising C alone, since a bigger CI covers some extra commands.

Intellectual Merit: Earlier studies examine what agent instruction files contain [1] and how their introduction relates to agent-authored pull requests [2]. This project takes a different angle by examining the checks maintainers have already configured.

The proposed contribution is evidence about which documented validation requirements are reflected in CI and where the two differ. A difference would not automatically indicate a mistake: some checks may intentionally run only locally or under specific conditions. The study will measure configuration coverage, without claiming that agents followed the instructions or that every CI check is required for merging.

Data Sourcing: I collected data from public GitHub repositories using Git. From a list of 308 well-known JavaScript and TypeScript repositories, I kept the 138 that have 2026 commits, a root package.json, a root AGENTS.md or CLAUDE.md, and GitHub Actions pull-request workflows.

For each repository, I recorded the 2026 snapshot date, commit SHA, and each saved file's source URL and MD5 hash. I classified 775 documented requirements as matched, missing, or unresolved, and recorded conditions and failure handling separately. I documented the classification rules and manually rechecked a random subset. Unclear cases remain unresolved. The dataset contains mainly counts, proportions, and categories derived from real repository files.

Background Knowledge:

1. [AGENTS.md documentation](https://agents.md/) — purpose and organization of agent instructions.
2. [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) — workflow triggers, conditions, and failure handling.
3. [npm scripts documentation](https://docs.npmjs.com/cli/v11/using-npm/scripts/) — how package scripts execute commands.

Related Work:

1. Chatlatanagulchai et al. (2025). “On the Use of Agentic Coding Manifests: An Empirical Study of Claude Code.” PROFES, pp. 543–551. [DOI](https://doi.org/10.1007/978-3-032-12089-2_40).
2. Arabat and Sayagh (2026). “Toward Instructions-as-Code: Understanding the Impact of Instruction Files on Agentic Pull Requests.” MSR, pp. 969–973. [DOI](https://doi.org/10.1145/3793302.3793601).
3. Mohsenimofidi et al. (2026). “Context Engineering for AI Agents in Open-Source Software.” MSR, pp. 194–198. [DOI](https://doi.org/10.1145/3793302.3793350).
4. Cardoen et al. (2024). “A Dataset of GitHub Actions Workflow Histories.” MSR. [DOI](https://doi.org/10.1145/3643991.3644867).
5. Saidani et al. (2022). “Improving the Prediction of Continuous Integration Build Failures Using Deep Learning.” Automated Software Engineering, 29(1). [DOI](https://doi.org/10.1007/s10515-021-00319-5).
6. Saidani et al. (2020). “Predicting Continuous Integration Build Failures Using Evolutionary Search.” Information and Software Technology, 128. [DOI](https://doi.org/10.1016/j.infsof.2020.106392).
