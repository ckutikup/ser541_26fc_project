import itertools
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
PROCESSED = ROOT / "data_processed"
VISUALS = ROOT / "visuals"

# the five features: four repo-level numbers and one requirement-level category
QUANT = ["n_requirements", "match_rate", "soft_rate", "n_pr_run_steps"]
QUAL = ["category"]
# whole-number features get a little jitter in the scatter plots so stacked points show up
INTEGER = {"n_requirements", "n_pr_run_steps"}

LABELS = {
    "n_requirements": "Documented validation requirements per repo",
    "match_rate": "Share of documented requirements matched in PR CI",
    "soft_rate": "Share of matched requirements that are conditional or can fail",
    "n_pr_run_steps": "run: steps in pull request workflows",
    "category": "Validation category",
}


def summary(repos, reqs):
    lines = ["Quantitative features (one row per repository; repos without a value are left out)", ""]
    lines.append(f"{'feature':<18}{'n':>6}{'min':>10}{'25%':>10}{'median':>10}{'75%':>10}{'max':>10}")
    for col in QUANT:
        s = repos[col].dropna()
        stats = [s.min(), s.quantile(0.25), s.median(), s.quantile(0.75), s.max()]
        lines.append(f"{col:<18}{len(s):>6}" + "".join(f"{v:>10.3f}" for v in stats))
    lines += ["", "Qualitative features (one row per documented requirement)", ""]
    for col in QUAL:
        counts = reqs[col].value_counts()
        top = counts[counts == counts.max()]
        low = counts[counts == counts.min()]
        lines.append(f"{col}: {len(counts)} categories, n = {counts.sum()}")
        lines.append("  most frequent: " + ", ".join(f"{k} ({v})" for k, v in top.items()))
        lines.append("  least frequent: " + ", ".join(f"{k} ({v})" for k, v in low.items()))
        lines.append("  all: " + ", ".join(f"{k} ({v})" for k, v in counts.items()))
    text = "\n".join(lines) + "\n"
    (PROCESSED / "summary.txt").write_text(text)
    print(text)


def correlations(repos):
    width = 16
    lines = []
    # spearman too, since n_pr_run_steps is very skewed
    for method in ["pearson", "spearman"]:
        corr = repos[QUANT].corr(method=method)
        lines += [f"{method.title()} correlation, pairwise complete repos (lower half only)", ""]
        lines.append(" " * width + "".join(f"{c:>{width}}" for c in QUANT))
        for i, row in enumerate(QUANT):
            cells = [f"{corr.loc[row, col]:>{width}.3f}" if j <= i else " " * width for j, col in enumerate(QUANT)]
            lines.append(f"{row:<{width}}" + "".join(cells))
        lines.append("")
    text = "\n".join(lines)
    (PROCESSED / "correlations.txt").write_text(text)
    print(text)


def tidy(ax):
    # no grid and no top/right border, they don't carry any data
    ax.spines[["top", "right"]].set_visible(False)


def scatter_plots(repos):
    rng = np.random.default_rng(494)  # fixed seed so the plots come out the same every run
    for x, y in itertools.combinations(QUANT, 2):
        data = repos[[x, y]].dropna()
        xs, ys = data[x].to_numpy(dtype=float), data[y].to_numpy(dtype=float)
        if x in INTEGER:
            xs = xs + rng.uniform(-0.25, 0.25, len(xs))
        if y in INTEGER:
            ys = ys + rng.uniform(-0.25, 0.25, len(ys))
        fig, ax = plt.subplots(figsize=(6.5, 4.8))
        ax.scatter(xs, ys, alpha=0.6, s=28, color="#2a6f97", edgecolor="white", linewidth=0.5)
        ax.set_xlabel(LABELS[x] + (" (jittered)" if x in INTEGER else ""))
        ax.set_ylabel(LABELS[y] + (" (jittered)" if y in INTEGER else ""))
        ax.set_title(f"{x} vs {y} (n = {len(data)} repos)")
        tidy(ax)
        if x == "n_pr_run_steps" or y == "n_pr_run_steps":
            # a few huge monorepo CIs squash everything else, so log scale this one
            # (symlog so repos with 0 run steps still show up)
            (ax.set_xscale if x == "n_pr_run_steps" else ax.set_yscale)("symlog", linthresh=1)
        fig.tight_layout()
        fig.savefig(VISUALS / f"scatter_{x}_vs_{y}.png", dpi=150)
        plt.close(fig)


def category_histogram(reqs):
    for col in QUAL:
        counts = reqs[col].value_counts()
        fig, ax = plt.subplots(figsize=(6.5, 4.2))
        ax.bar(counts.index, counts.values, color="#2a6f97")
        for i, v in enumerate(counts.values):
            ax.text(i, v, str(v), ha="center", va="bottom", fontsize=9)
        ax.set_xlabel(LABELS[col])
        ax.set_ylabel("Documented requirements")
        ax.set_title(f"Documented requirements by {col} (n = {counts.sum()})")
        tidy(ax)
        fig.tight_layout()
        fig.savefig(VISUALS / f"hist_{col}.png", dpi=150)
        plt.close(fig)


def status_by_category(reqs):
    # extra one: how matched / missing / unresolved splits inside each category
    table = pd.crosstab(reqs["category"], reqs["status"])
    table = table.reindex(columns=["matched", "missing", "unresolved"], fill_value=0)
    table = table.loc[table.sum(axis=1).sort_values(ascending=False).index]
    share = table.div(table.sum(axis=1), axis=0)
    fig, ax = plt.subplots(figsize=(7, 4.6))
    left = pd.Series(0.0, index=share.index)
    colors = {"matched": "#2a6f97", "missing": "#d1495b", "unresolved": "#b0b0b0"}
    for status in share.columns:
        ax.barh(share.index, share[status], left=left, color=colors[status], label=status)
        left += share[status]
    ax.set_xlabel("Share of documented requirements")
    ax.set_title("Requirement status by validation category")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3, fontsize=8, frameon=False)
    ax.invert_yaxis()
    tidy(ax)
    fig.tight_layout()
    fig.savefig(VISUALS / "status_by_category.png", dpi=150)
    plt.close(fig)


def main():
    VISUALS.mkdir(exist_ok=True)
    repos = pd.read_csv(PROCESSED / "repos.csv")
    reqs = pd.read_csv(PROCESSED / "requirements.csv")
    summary(repos, reqs)
    correlations(repos)
    scatter_plots(repos)
    category_histogram(reqs)
    status_by_category(reqs)


if __name__ == "__main__":
    main()
