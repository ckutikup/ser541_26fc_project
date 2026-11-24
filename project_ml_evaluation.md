#### SER541: Statistical Evaluation
#### Do Agent Instructions Match CI Checks?
#### Charith Kutikuppala
#### November 24, 2026

## Evaluation Metrics
### Metric 1
**Name:** Accuracy

**Choice Justification:** The model predicts one of two labels for each documented requirement, matched in pull request CI or not. The two labels are close to even (54.3% matched in the training set and 54.9% in the test set), so accuracy isn't dominated by one label and is a fair measure of how often the model is right.

**Interpretation:** Accuracy is the share of test requirements that get the right label. Always guessing matched would score 0.549 on this test set, so a model has to beat that before it's learning anything from the inputs. The best model scores 0.614, which is 94 of the 153 test requirements.

### Metric 2
**Name:** F1 score, with matched as the positive label

**Choice Justification:** Accuracy doesn't show which way the mistakes go. F1 combines precision and recall for matched, so it's only high if the model finds the matched requirements without also calling unmatched ones matched. That second kind of mistake matters most here, because calling a documented check matched when CI doesn't run it would hide exactly the gaps this project is looking for. F1 has to be read next to accuracy, though, since always predicting matched gets recall 1 and an F1 of 0.709 on this test set while being useless.

## Alternative Models
### Baseline
**Construction:** The baseline only uses one input, category. For each category it predicts the most common label in the training data, which comes out as not matched for test and matched for build, combined, format, lint and typecheck. This is the single-feature baseline from Skiena, and it's much simpler than the initial model, which is a decision tree (entropy splits, no depth limit) grown on all six preregistered inputs: category and kind (one-hot encoded) plus n_pr_run_steps, n_pr_workflows, n_scripts and instr_lines. I used category instead of a cutoff on one of the repo-level counts because category describes the requirement itself, so it carries over to repos the model hasn't seen.

**Evaluation:** Accuracy 0.601 and F1 0.647. It's a reasonable competitor, above the 0.549 from always guessing matched, and it turned out to be hard to beat. The initial tree only gets 0.562 accuracy and 0.630 F1, so it's worse than the baseline on both metrics. The initial tree has 161 leaves and gets 0.895 accuracy on its own training data, and 126 of those leaves only hold requirements from one repo. It learned the training repos instead of a pattern that works on new ones.

### Alternative 1
**Construction:** Same as the initial model but with the depth capped at 4.

**Evaluation:** Accuracy 0.510 and F1 0.390, the worst of all the models. It only predicts matched for 25.5% of the test requirements when 54.9% are matched, so its recall for matched drops to 0.286. With only four levels of splits on the repo counts, most test requirements end up on the not matched side.

### Alternative 2
**Construction:** Same as the initial model but every leaf has to hold at least 20 training requirements (min_samples_leaf=20).

**Evaluation:** Accuracy 0.608 and F1 0.655, better than the initial model and slightly better than the baseline. The tree shrinks to 22 leaves and no leaf comes from a single repo (the median is 4.5 repos per leaf), so each leaf is a pattern shared by several projects. Almost all of its splits are on the repo-level counts. Category only shows up through build and lint, and kind isn't used.

### Alternative 3
**Construction:** Same as Alternative 2 (at least 20 requirements per leaf) but trained only on the three preregistered features A, B and C: n_pr_run_steps, n_scripts and instr_lines.

**Evaluation:** Accuracy 0.614 and F1 0.659, the best of all the models, with precision 0.640 and recall 0.679 for matched. Dropping category, kind and n_pr_workflows didn't hurt, which fits Alternative 2 barely using them. n_scripts carries the most weight in the tree (importance 0.510), then n_pr_run_steps (0.326) and instr_lines (0.164). Since all three inputs are repo-level, this model gives every requirement from the same repo the same prediction.

## Best Model

**Model:** Alternative 3, the entropy decision tree on n_pr_run_steps, n_scripts and instr_lines with at least 20 requirements per leaf (`models/tree_abc_leaf20.pkl`). The margins are small. It gets 2 more test requirements right than the baseline and 1 more than Alternative 2, out of 153 requirements from 18 test repos. So the main thing the evaluation shows is that the repo-level counts only add a little over knowing the category, and the gains are real only when the tree is kept from fitting single repos.
