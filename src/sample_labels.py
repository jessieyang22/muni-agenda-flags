"""Draw a random sample of flagged matters for hand-labeling, and score precision from the label files.

draw:      python src/sample_labels.py draw [seed]   -> data/label_sample_seed<seed>.csv (empty true_flag column)
precision: python src/sample_labels.py                -> prints precision for data/labels_v*_flagged.csv
Labels are the author's (an AI model reading the item title), not a muni credit professional's.
"""
import sys, math, pathlib
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def draw(seed=11, n=60):
    u = pd.read_csv(ROOT / "results" / "flagged_matters.csv")
    s = u.sample(n, random_state=seed)[["key", "issuer", "first_date", "cats", "title"]].reset_index(drop=True)
    s["true_flag"] = ""
    s.to_csv(ROOT / "data" / f"label_sample_seed{seed}.csv", index=False)


def precision():
    rows = []
    for f in sorted((ROOT / "data").glob("labels_v*_flagged.csv")):
        d = pd.read_csv(f)
        k, n = int(d.true_flag.sum()), len(d)
        lo, hi = wilson(k, n)
        print(f"{f.name}: {k}/{n} = {k/n:.0%} (95% CI {lo:.0%} to {hi:.0%})")
        rows.append(dict(file=f.name, n=n, correct=k, precision=round(k / n, 3), ci_low=round(lo, 3), ci_high=round(hi, 3)))
        sys.path.insert(0, str(ROOT / "src"))
        import classify
        still = d[d.title.map(lambda t: bool(classify.classify(t)))]
        k2, n2 = int(still.true_flag.sum()), len(still)
        print(f"  re-scored with final rules: {n2} of {n} labeled items are still flagged; {k2}/{n2} = {k2/n2:.0%} correct")
        rows[-1].update(still_flagged=n2, still_correct=k2)
        by = d.assign(cat=d.cats.str.split(",").str[0]).groupby("cat").true_flag.agg(["sum", "size"])
        print(by.to_string())
    pd.DataFrame(rows).to_csv(ROOT / "results" / "precision.csv", index=False)


if __name__ == "__main__":
    draw(int(sys.argv[2]) if len(sys.argv) > 2 else 11) if sys.argv[1:2] == ["draw"] else precision()
