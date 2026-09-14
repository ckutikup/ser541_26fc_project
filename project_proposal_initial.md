#### SER541: Project Proposal
#### Do Agent Instructions Match CI Checks?
#### Anonymous
#### September 13, 2026

Keywords: Coding-agent instructions; GitHub Actions; Software validation

Description: Developers use files such as AGENTS.md and CLAUDE.md to tell coding agents how to work on a project. These instructions often ask agents to run tests, check formatting, or verify types before submitting changes. I want to investigate whether the project's GitHub Actions workflows include corresponding checks for pull requests.

I will study JavaScript and TypeScript repositories and ask two questions: Which documented validation requirements have matching CI checks? How often are those checks conditional or allowed to fail? Matching will involve following commands into package.json scripts and referenced workflows, rather than comparing command names alone. I will use Python to calculate the proportion of documented requirements matched by CI in each repository, compare validation categories, and visualize the results.

Intellectual Merit: Earlier studies examine what agent instruction files contain [1] and how their introduction relates to agent-authored pull requests [2]. ContextCov explores generating executable checks from instructions [3]. This project takes a different angle by examining the checks maintainers have already configured.

The proposed contribution is evidence about which documented validation requirements are reflected in CI and where the two differ. A difference would not automatically indicate a mistake: some checks may intentionally run only locally or under specific conditions. The study will measure configuration coverage, without claiming that agents followed the instructions or that every CI check is required for merging.

Data Sourcing: I will collect data directly from public GitHub repositories using GitHub search, the REST API, and Git. I will first inspect ten repositories to test the collection and classification process, then aim for approximately 50 eligible repositories. These will have 2026 commits, a root package.json, a root AGENTS.md or CLAUDE.md, and GitHub Actions pull-request workflows.

For each repository, I will record the 2026 snapshot date, commit SHA, relevant files, and selection criteria. I will classify documented requirements as matched, apparently missing, or unresolved, and record conditions and failure handling separately. I will document the classification rules and manually recheck a subset. Unclear cases will remain unresolved. The dataset will contain mainly counts, proportions, and categories derived from real repository files. Collection will respect repository licenses and API limits.

Background Knowledge:

1. [AGENTS.md documentation](https://agents.md/) — purpose and organization of agent instructions.
2. [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax) — workflow triggers, conditions, and failure handling.
3. [npm scripts documentation](https://docs.npmjs.com/cli/v11/using-npm/scripts/) — how package scripts execute commands.

Related Work:

1. Chatlatanagulchai et al. (2025). “On the Use of Agentic Coding Manifests: An Empirical Study of Claude Code.” PROFES, pp. 543–551. [DOI](https://doi.org/10.1007/978-3-032-12089-2_40).
2. Arabat and Sayagh (2026). “Toward Instructions-as-Code: Understanding the Impact of Instruction Files on Agentic Pull Requests.” MSR, pp. 969–973. [DOI](https://doi.org/10.1145/3793302.3793601).
3. Sharma (2026). “ContextCov: Bridging the Gap Between Developer Intent and Autonomous Agent Execution.” Additional preprint, arXiv:2603.00822v2. [Full text](https://arxiv.org/html/2603.00822v2).