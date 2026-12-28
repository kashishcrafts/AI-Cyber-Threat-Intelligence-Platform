"""Check how much of the recorded 99.79% survives a fairer test.

    python audit/leakage_audit.py data/MachineLearningCSV.zip

Accepts the zip or a folder of the CSV files. Writes to audit/output/:
  results.json, results.md, and one confusion matrix image per setup,
  each drawn from the predictions made in this run.

Setups:
  original     200,000-row sample, random 80/20 split, as in the notebook
  unseen rows  the same model, scored only on test rows with no copy in train
  deduplicated duplicates removed before sampling and splitting
  later days   attack or benign, trained Monday to Wednesday, tested Thursday and Friday
"""

import argparse
import io
import json
import zipfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

SEED = 42
SAMPLE = 200_000
EARLY_DAYS = ("monday", "tuesday", "wednesday")
OUTPUT = Path(__file__).parent / "output"


def read_files(source):
    source = Path(source)
    if source.is_dir():
        for path in sorted(source.rglob("*.csv")):
            yield path.name, path.open("rb")
        return
    with zipfile.ZipFile(source) as archive:
        for name in sorted(archive.namelist()):
            if name.lower().endswith(".csv") and "__MACOSX" not in name:
                yield Path(name).name, io.BytesIO(archive.read(name))


def load(source):
    frames = []
    for name, handle in read_files(source):
        with handle:
            # The web attack labels are Windows-1252, not UTF-8.
            frame = pd.read_csv(handle, encoding="cp1252", low_memory=False)
        frame.columns = frame.columns.str.strip()
        frame["_day"] = name.lower().split("-")[0]
        frames.append(frame)
    if not frames:
        raise SystemExit(f"No CSV files found in {source}")
    data = pd.concat(frames, ignore_index=True)
    data["Label"] = data["Label"].astype(str).str.strip()
    features = [column for column in data.columns if column not in ("Label", "_day")]
    data[features] = data[features].apply(pd.to_numeric, errors="coerce")
    data = data.replace([np.inf, -np.inf], np.nan).dropna().reset_index(drop=True)
    return data, features


def fingerprints(frame, features):
    return pd.util.hash_pandas_object(frame[features], index=False)


def score(truth, predicted):
    precision, recall, f1, _ = precision_recall_fscore_support(
        truth, predicted, average="macro", zero_division=0
    )
    benign = np.asarray(truth) == "BENIGN"
    false_alarms = (np.asarray(predicted)[benign] != "BENIGN").mean() if benign.any() else float("nan")
    return {
        "test_rows": int(len(truth)),
        "accuracy": float(accuracy_score(truth, predicted)),
        "macro_precision": float(precision),
        "macro_recall": float(recall),
        "macro_f1": float(f1),
        "benign_false_positive_rate": float(false_alarms),
    }


def draw_matrix(truth, predicted, title, path):
    labels = sorted(set(truth) | set(predicted))
    size = max(6, 0.7 * len(labels))
    figure, axis = plt.subplots(figsize=(size + 2, size))
    ConfusionMatrixDisplay(confusion_matrix(truth, predicted, labels=labels), display_labels=labels).plot(
        ax=axis, cmap="Blues", xticks_rotation=90, colorbar=False, values_format="d"
    )
    axis.set_title(title)
    figure.savefig(path, bbox_inches="tight", dpi=150)
    plt.close(figure)


def forest():
    return RandomForestClassifier(n_estimators=100, random_state=SEED, n_jobs=-1)


def baselines(train, test, features):
    majority = DummyClassifier(strategy="most_frequent").fit(train[features], train["Label"])
    found = {"always the majority class": score(test["Label"], majority.predict(test[features]))}
    if "Destination Port" in features:
        port = DecisionTreeClassifier(random_state=SEED).fit(train[["Destination Port"]], train["Label"])
        found["destination port only"] = score(test["Label"], port.predict(test[["Destination Port"]]))
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", help="MachineLearningCSV.zip or a folder of its CSV files")
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)

    data, features = load(args.source)
    marks = fingerprints(data, features)
    report = {
        "rows_after_cleaning": int(len(data)),
        "features": len(features),
        "label_counts": data["Label"].value_counts().to_dict(),
        "rows_that_repeat_an_earlier_row": float(marks.duplicated().mean()),
        "rows_with_conflicting_labels": float((data.groupby(marks)["Label"].transform("nunique") > 1).mean()),
        "setups": {},
    }

    sample = data.sample(n=min(SAMPLE, len(data)), random_state=SEED)
    train, test = train_test_split(sample, test_size=0.2, random_state=SEED)
    predicted = forest().fit(train[features], train["Label"]).predict(test[features])
    seen = fingerprints(test, features).isin(set(fingerprints(train, features))).to_numpy()
    report["test_rows_with_a_copy_in_train"] = float(seen.mean())
    report["setups"]["original"] = score(test["Label"], predicted)
    report["setups"]["original"]["baselines"] = baselines(train, test, features)
    report["per_class_original"] = classification_report(
        test["Label"], predicted, output_dict=True, zero_division=0
    )
    draw_matrix(test["Label"], predicted, "Random Forest, original split", OUTPUT / "confusion_original.png")
    if (~seen).any():
        report["setups"]["unseen rows"] = score(test["Label"][~seen], predicted[~seen])

    unique = data[~marks.duplicated()]
    sample = unique.sample(n=min(SAMPLE, len(unique)), random_state=SEED)
    train, test = train_test_split(sample, test_size=0.2, random_state=SEED)
    predicted = forest().fit(train[features], train["Label"]).predict(test[features])
    report["setups"]["deduplicated"] = score(test["Label"], predicted)
    report["setups"]["deduplicated"]["baselines"] = baselines(train, test, features)
    draw_matrix(test["Label"], predicted, "Random Forest, deduplicated", OUTPUT / "confusion_deduplicated.png")

    # Thursday and Friday contain attack types that never appear earlier in the
    # week, so this setup can only ask "attack or benign".
    binary = unique.assign(Label=np.where(unique["Label"] == "BENIGN", "BENIGN", "ATTACK"))
    early = binary["_day"].isin(EARLY_DAYS)
    if early.any() and (~early).any():
        train = binary[early].sample(n=min(SAMPLE, int(early.sum())), random_state=SEED)
        test = binary[~early].sample(n=min(SAMPLE // 4, int((~early).sum())), random_state=SEED)
        predicted = forest().fit(train[features], train["Label"]).predict(test[features])
        report["setups"]["later days"] = score(test["Label"], predicted)
        report["setups"]["later days"]["baselines"] = baselines(train, test, features)
        draw_matrix(test["Label"], predicted, "Random Forest, later days", OUTPUT / "confusion_later_days.png")

    (OUTPUT / "results.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    lines = [
        "| Setup | Test rows | Accuracy | Macro precision | Macro recall | Macro F1 | Benign false positives |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, cell in report["setups"].items():
        for label, row in [(name, cell)] + [(f"{name}, {k}", v) for k, v in cell.get("baselines", {}).items()]:
            lines.append(
                f"| {label} | {row['test_rows']:,} | {row['accuracy']:.2%} | {row['macro_precision']:.2%} | "
                f"{row['macro_recall']:.2%} | {row['macro_f1']:.2%} | {row['benign_false_positive_rate']:.2%} |"
            )
    lines += [
        "",
        f"Rows that repeat an earlier row: {report['rows_that_repeat_an_earlier_row']:.1%}.",
        f"Test rows with an exact copy in train (original split): {report['test_rows_with_a_copy_in_train']:.1%}.",
    ]
    (OUTPUT / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
