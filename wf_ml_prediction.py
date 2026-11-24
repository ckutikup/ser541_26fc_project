import pickle
from pathlib import Path

from wf_ml_training import encode

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "models"


def load(name):
    with (MODELS / f"{name}.pkl").open("rb") as f:
        return pickle.load(f)


def predict_proba(name, rows):
    # chance of matched for each row (the baseline only gives 0 or 1)
    model = load(name)
    if model["type"] == "category_majority":
        return rows["category"].map(model["labels"]).fillna(model["default"]).to_numpy()
    x = encode(rows, model["columns"])
    return model["tree"].predict_proba(x)[:, 1]


def predict(name, rows):
    # 1 = matched in PR CI, 0 = not matched
    return (predict_proba(name, rows) >= 0.5).astype(int)
