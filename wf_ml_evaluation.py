from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.tree import export_text

import wf_ml_prediction
import wf_ml_training
from wf_ml_training import ABC, SEED, TREES

ROOT = Path(__file__).resolve().parent
PROCESSED = ROOT / "data_processed"
EVALUATION = ROOT / "evaluation"
MODEL_NAMES = ["baseline", *TREES]
# two records from the test set, so the model never saw these repos
RECORDS = [("statelyai/xstate", "typecheck"), ("mui/material-ui", "test:unit")]


def load_rows():
    # one row per documented requirement, with the repo-level inputs joined on
    reqs = pd.read_csv(PROCESSED / "requirements.csv")
    repos = pd.read_csv(PROCESSED / "repos.csv")
    rows = reqs.merge(repos[["repo", *wf_ml_training.NUMERIC]], on="repo")
    rows["matched"] = (rows["status"] == "matched").astype(int)
    keep = ["repo", "target", *wf_ml_training.CATEGORICAL, *wf_ml_training.NUMERIC, "status", "matched"]
    return rows[keep]


def split(rows):
    # 5 folds grouped by repo, one fold is the test set (about 20%). a repo's requirements all share the
    # same repo-level numbers, so keeping each repo on one side stops the model from just recognizing repos.
    # the folds are also stratified so both sets keep about the same share of matched requirements
    folds = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    train_idx, test_idx = next(folds.split(rows, rows["matched"], rows["repo"]))
    train, test = rows.iloc[train_idx], rows.iloc[test_idx]
    train.to_csv(PROCESSED / "train.csv", index=False)
    test.to_csv(PROCESSED / "test.csv", index=False)
    return train, test


def scores(name, rows):
    pred = wf_ml_prediction.predict(name, rows)
    return accuracy_score(rows["matched"], pred), f1_score(rows["matched"], pred)


def evaluate(train, test):
    lines = [
        f"train: {len(train)} requirements from {train['repo'].nunique()} repos, "
        f"{train['matched'].mean():.3f} matched ({len(train) / (len(train) + len(test)):.1%})",
        f"test: {len(test)} requirements from {test['repo'].nunique()} repos, "
        f"{test['matched'].mean():.3f} matched ({len(test) / (len(train) + len(test)):.1%})",
        "",
        f"{'model':<18}{'accuracy':>10}{'f1':>10}",
    ]
    results = {}
    for name in MODEL_NAMES:
        results[name] = scores(name, test)
        lines.append(f"{name:<18}{results[name][0]:>10.3f}{results[name][1]:>10.3f}")

    # best of the trees on test accuracy, f1 breaks a tie
    best = max(TREES, key=lambda n: results[n])
    lines += ["", f"best model: {best}", "", f"{best} on the test set split by category", ""]
    lines.append(f"{'category':<12}{'n':>6}{'matched':>10}{'accuracy':>10}{'f1':>10}")
    for category, part in test.groupby("category"):
        acc, f1 = scores(best, part)
        lines.append(f"{category:<12}{len(part):>6}{part['matched'].mean():>10.3f}{acc:>10.3f}{f1:>10.3f}")

    baseline = wf_ml_prediction.load("baseline")
    rule = ", ".join(f"{c} -> {'matched' if v else 'not matched'}" for c, v in baseline["labels"].items())
    lines += ["", f"baseline rule: {rule}"]
    text = "\n".join(lines) + "\n"
    (EVALUATION / "summary.txt").write_text(text)
    print(text)

    # the best tree written out, so its splits can be checked by hand
    model = wf_ml_prediction.load(best)
    importances = ", ".join(f"{c} {v:.3f}" for c, v in zip(model["columns"], model["tree"].feature_importances_,
                                                           strict=True))
    tree_text = export_text(model["tree"], feature_names=model["columns"], show_weights=True)
    (EVALUATION / "best_tree.txt").write_text(f"feature importances: {importances}\n\n{tree_text}")
    return best


def records(best, rows):
    lines = []
    for repo, target in RECORDS:
        row = rows[(rows["repo"] == repo) & (rows["target"] == target)]
        model = wf_ml_prediction.load(best)
        x = wf_ml_training.encode(row, model["columns"])
        # the tree nodes this record passes through, root first
        path = model["tree"].decision_path(x).indices
        tree = model["tree"].tree_
        steps = []
        for node in path[:-1]:
            name = model["columns"][tree.feature[node]]
            side = "<=" if x.iloc[0][name] <= tree.threshold[node] else ">"
            steps.append(f"{name} = {x.iloc[0][name]} {side} {tree.threshold[node]:.1f}")
        leaf = tree.value[path[-1]][0]
        lines += [
            row.to_csv(index=False).strip(),
            f"in test set: {repo in set(rows.attrs['test_repos'])}",
            f"predicted chance of matched: {wf_ml_prediction.predict_proba(best, row)[0]:.3f}",
            "path: " + " | ".join(steps),
            f"leaf: {tree.n_node_samples[path[-1]]} training requirements, share matched {leaf[1] / leaf.sum():.3f}",
            "",
        ]
    text = "\n".join(lines)
    (EVALUATION / "records.txt").write_text(text)
    print(text)


def experiments(best, train):
    # engineered inputs: start from a typical requirement (most common category and kind, medians for the
    # numbers), then move features through their training percentiles and watch the predicted chance of matched
    base = {"category": train["category"].mode()[0], "kind": train["kind"].mode()[0]}
    for col in wf_ml_training.NUMERIC:
        base[col] = train[col].median()
    levels = [10, 25, 50, 75, 90]
    values = {col: [train[col].quantile(q / 100) for q in levels] for col in ABC}
    names = dict(zip(ABC, "ABC", strict=True))

    def run(change):
        # "one": the base input with the change. "avg": the change applied to every training requirement,
        # averaged, so the trend doesn't hang on one made-up input
        one = wf_ml_prediction.predict_proba(best, pd.DataFrame([{**base, **change}]))[0]
        avg = wf_ml_prediction.predict_proba(best, train.assign(**change)).mean()
        return f"one {one:.3f}, avg {avg:.3f}"

    lines = ["base input: " + ", ".join(f"{k}={v}" for k, v in base.items()), ""]
    for col in ABC:
        lines.append(f"vary {names[col]} ({col})")
        lines += [f"  p{q}: {col}={v:g} -> {run({col: v})}" for q, v in zip(levels, values[col], strict=True)]
        lines.append("")
    for a, b in [("n_pr_run_steps", "n_scripts"), ("n_scripts", "instr_lines"), ("n_pr_run_steps", "instr_lines")]:
        for mode in ("together", "inversely"):
            b_values = values[b] if mode == "together" else values[b][::-1]
            lines.append(f"vary {names[a]} and {names[b]} {mode}")
            lines += [f"  {a}={va:g}, {b}={vb:g} -> {run({a: va, b: vb})}"
                      for va, vb in zip(values[a], b_values, strict=True)]
            lines.append("")
    text = "\n".join(lines)
    (EVALUATION / "experiments.txt").write_text(text)
    print(text)


def main():
    EVALUATION.mkdir(exist_ok=True)
    rows = load_rows()
    train, test = split(rows)
    rows.attrs["test_repos"] = test["repo"].unique()
    wf_ml_training.main(train)
    best = evaluate(train, test)
    records(best, rows)
    experiments(best, train)


if __name__ == "__main__":
    main()
