import pickle
from pathlib import Path

import pandas as pd
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "models"
SEED = 541

# inputs from the preregistration. category and kind are one-hot encoded, the rest are repo-level counts
CATEGORICAL = ["category", "kind"]
NUMERIC = ["n_pr_run_steps", "n_pr_workflows", "n_scripts", "instr_lines"]
# features A, B and C
ABC = ["n_pr_run_steps", "n_scripts", "instr_lines"]


def encode(rows, columns=None):
    x = pd.get_dummies(rows[CATEGORICAL + NUMERIC], columns=CATEGORICAL, dtype=int)
    if columns is not None:
        # a single input won't have every category, so line it up with the training columns
        x = x.reindex(columns=columns, fill_value=0)
    return x


def save(name, model):
    MODELS.mkdir(exist_ok=True)
    with (MODELS / f"{name}.pkl").open("wb") as f:
        pickle.dump(model, f)


def train_baseline(train):
    # single-feature model on category: predict the most common label of that category in the training data.
    # category describes the requirement itself, so unlike a cutoff on a repo-level count it can carry over
    # to repos the model hasn't seen
    labels = (train.groupby("category")["matched"].mean() >= 0.5).astype(int).to_dict()
    default = int(train["matched"].mean() >= 0.5)
    model = {"type": "category_majority", "labels": labels, "default": default}
    save("baseline", model)
    return model


# the initial tree and the alternatives. each alternative changes one thing from the initial model
TREES = {
    "tree_initial": {"inputs": "all", "max_depth": None, "min_samples_leaf": 1},
    "tree_depth4": {"inputs": "all", "max_depth": 4, "min_samples_leaf": 1},
    "tree_leaf20": {"inputs": "all", "max_depth": None, "min_samples_leaf": 20},
    "tree_abc_leaf20": {"inputs": "abc", "max_depth": None, "min_samples_leaf": 20},
}


def train_tree(name, train):
    settings = TREES[name]
    x = encode(train)
    if settings["inputs"] == "abc":
        x = x[ABC]
    # entropy, so splits are picked by information gain
    tree = DecisionTreeClassifier(criterion="entropy", max_depth=settings["max_depth"],
                                  min_samples_leaf=settings["min_samples_leaf"], random_state=SEED)
    tree.fit(x, train["matched"])
    model = {"type": "tree", "tree": tree, "columns": list(x.columns)}
    save(name, model)
    return model


def main(train):
    train_baseline(train)
    for name in TREES:
        train_tree(name, train)


if __name__ == "__main__":
    main(pd.read_csv(ROOT / "data_processed" / "train.csv"))
