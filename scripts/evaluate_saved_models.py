"""Re-evaluate saved policy models with corrected label mapping and train the
missing gradient-boosting baseline on the same group split.

Run after `backend.machine_learning.train_models`.
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import f1_score

from backend.database.session import SessionLocal
from backend.machine_learning.train_models import (
    MODEL_DIR, REPORT_DIR, RANDOM_SEED, TOTAL_ROWS, evaluate_model,
    top_k_accuracy,
)
from backend.models.models import ModelVersion, TrainingHistory
from backend.seed import seed_database
from backend.machine_learning.train_models import build_models

PROCESSED = Path("dataset/processed/policy_sample.npz")
z = np.load(PROCESSED)
X, y, groups = z["X"], z["y"], z["groups"]
X_train, y_train = X[groups <= 7], y[groups <= 7]
X_val, y_val = X[groups == 8], y[groups == 8]
X_test, y_test = X[groups == 9], y[groups == 9]

metadata_path = MODEL_DIR / "metadata.json"
metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
existing = metadata.get("models", {})


def measure_model(name: str, model) -> dict:
    started = time.perf_counter()
    probabilities = model.predict_proba(X_test)
    inference_seconds = time.perf_counter() - started
    classes = np.asarray(model.classes_)
    predictions = classes[np.argmax(probabilities, axis=1)]
    present = np.unique(y_test)
    metrics = {
        "top_1_accuracy": round(float(np.mean(predictions == y_test)), 4),
        "top_3_accuracy": round(top_k_accuracy(y_test, probabilities, classes, 3), 4),
        "top_5_accuracy": round(top_k_accuracy(y_test, probabilities, classes, 5), 4),
        "macro_f1": round(float(f1_score(y_test, predictions, average="macro", labels=present, zero_division=0)), 4),
        "test_rows": int(len(y_test)),
        "inference_latency_ms_per_row": round(inference_seconds / len(y_test) * 1000, 4),
        "classes_seen_in_training": int(len(classes)),
        "model_size_kb": round((MODEL_DIR / f"{name}.joblib").stat().st_size / 1024, 1),
    }
    if len(y_val):
        val_proba = model.predict_proba(X_val)
        metrics["validation_top_1"] = round(float(np.mean(classes[np.argmax(val_proba, axis=1)] == y_val)), 4)
    previous = existing.get(name, {})
    if "train_seconds" in previous:
        metrics["train_seconds"] = previous["train_seconds"]
    return metrics


results = {}
for name in ["decision_tree", "logistic_regression", "random_forest", "mlp"]:
    path = MODEL_DIR / f"{name}.joblib"
    if not path.exists():
        continue
    print(f"evaluating {name}", flush=True)
    results[name] = measure_model(name, joblib.load(path))

# Gradient boosting is constrained to the 50 most frequent move classes.
# HistGradientBoosting fits one tree per class per iteration; the full 1,743
# observed labels make training and inference impractical for a playable level.
# The test set remains the full label set, so metrics penalize every rare move.
print("training gradient_boosting on top-50 classes", flush=True)
started = time.time()
counts = Counter(y_train.tolist())
top_labels = [label for label, _ in counts.most_common(50)]
keep = np.isin(y_train, top_labels)
gb = HistGradientBoostingClassifier(
    max_iter=8, max_leaf_nodes=15, learning_rate=0.1, random_state=RANDOM_SEED,
)
gb.fit(X_train[keep][:15_000], y_train[keep][:15_000])
joblib.dump(gb, MODEL_DIR / "gradient_boosting.joblib", compress=3)
metrics = measure_model("gradient_boosting", gb)
metrics["train_seconds"] = round(time.time() - started, 1)
results["gradient_boosting"] = metrics
print(f"gradient_boosting: {metrics}", flush=True)

metadata["models"] = results
metadata["evaluation_note"] = (
    "Metrics were recomputed after correcting class-index-to-label mapping. "
    "Gradient boosting is trained on the 50 most frequent move classes for deployable latency; "
    "its metrics still count misses on all test labels."
)
metadata["evaluated_at"] = datetime.now(timezone.utc).isoformat()
MODEL_DIR.mkdir(parents=True, exist_ok=True)
(MODEL_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
(REPORT_DIR / "model_comparison.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

lines = [
    "# Experiment A: Move-Policy Model Comparison", "",
    f"Run: `{metadata.get('run_id', 'local')}`  ",
    f"Sample: **{len(y):,}** rows; train/validation/test **{len(y_train):,}/{len(y_val):,}/{len(y_test):,}**  ",
    f"Dataset rows available: **{TOTAL_ROWS:,}**", "",
    "| Model | Top-1 | Top-3 | Top-5 | Macro F1 | Latency ms/row | Size KB |",
    "|---|---:|---:|---:|---:|---:|---:|",
]
for name, m in results.items():
    lines.append(
        f"| {name} | {m['top_1_accuracy']:.4f} | {m['top_3_accuracy']:.4f} | {m['top_5_accuracy']:.4f} | "
        f"{m['macro_f1']:.4f} | {m['inference_latency_ms_per_row']:.4f} | {m['model_size_kb']:.1f} |"
    )
lines += [
    "", "## Methodology and limitations", "",
    "- 12-plane board encoding; no side-to-move feature because the CSV does not provide one.",
    "- Exact-position hash groups keep identical boards in one split.",
    "- Near-duplicate positions are not grouped; the CSV has no game IDs or histories.",
    "- Promotions are excluded because from/to labels cannot identify the promoted piece.",
    "- Low top-1 accuracy reflects a small 40k sample of mostly unique positions and missing contextual features; it is not evidence of chess strength.",
    "- Gradient boosting is constrained to the 50 most frequent move classes; its scores still count misses on all test labels.",
    "- Random Forest uses the compact 30-tree configuration to keep cold load and inference practical.",
    "- The policy is a candidate prior only. python-chess remains the authority for legality.",
]
(REPORT_DIR / "MODEL_COMPARISON.md").write_text("\n".join(lines), encoding="utf-8")

seed_database()
db = SessionLocal()
try:
    for name, metrics in results.items():
        row = db.query(ModelVersion).filter(ModelVersion.algorithm == name).order_by(ModelVersion.created_at.desc()).first()
        if row is None:
            row = ModelVersion(
                name=f"{name}_reevaluated", algorithm=name,
                path=str(MODEL_DIR / f"{name}.joblib"), metrics=metrics,
                notes="Policy model trained on CHESS_DATA.csv; metrics recomputed with label mapping fixed.",
            )
            db.add(row)
            db.flush()
            db.add(TrainingHistory(
                model_version_id=row.id, dataset_rows=TOTAL_ROWS,
                train_rows=len(y_train), validation_rows=len(y_val), test_rows=len(y_test),
                params={"seed": RANDOM_SEED, "split": "board-position-hash modulo 10"},
                metrics=metrics,
            ))
        else:
            row.metrics = metrics
            training = db.query(TrainingHistory).filter(TrainingHistory.model_version_id == row.id).first()
            if training:
                training.metrics = metrics
    db.commit()
finally:
    db.close()

print("Updated model metrics and reports")
