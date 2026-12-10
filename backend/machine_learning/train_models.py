"""Reproducible baseline move-policy training on CHESS_DATA.csv.

Usage:
    .venv/Scripts/python.exe -m backend.machine_learning.train_models --sample-size 60000

Design notes:
- Rows are sampled deterministically across the whole file, not just the first N.
- Splits are grouped by exact board position hash. This prevents identical
  positions crossing splits but cannot prevent every near-duplicate position.
- The dataset has no side-to-move feature. We do not infer it from the target
  and feed it back as an input (target leakage). The learned policy is therefore
  a board-to-move prior, not a complete legal move generator.
- Promotion choices are excluded from the 4096-class target because from/to
  alone cannot distinguish underpromotion.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import f1_score
from sklearn.neural_network import MLPClassifier
from sklearn.tree import DecisionTreeClassifier

from backend.core.config import ROOT_DIR
from backend.database.session import SessionLocal
from backend.machine_learning.features import CODE_TO_CHANNEL, MOVE_CLASSES, SQUARE_INDEX
from backend.models.models import ModelVersion, TrainingHistory
from backend.seed import seed_database

CSV = ROOT_DIR / "CHESS_DATA.csv"
MODEL_DIR = ROOT_DIR / "trained_models"
REPORT_DIR = ROOT_DIR / "experiments"
PROCESSED_DIR = ROOT_DIR / "dataset" / "processed"
RANDOM_SEED = 42
TOTAL_ROWS = 2_632_753


def load_sample(sample_size: int, seed: int = RANDOM_SEED) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Stream the CSV and deterministically sample valid, non-promotion rows."""
    rng = np.random.default_rng(seed)
    feature_blocks: list[np.ndarray] = []
    label_blocks: list[np.ndarray] = []
    group_blocks: list[np.ndarray] = []
    collected = 0
    sampled = 0
    chunks = 0

    for chunk in pd.read_csv(
        CSV, dtype=str, keep_default_na=False, chunksize=200_000,
        usecols=lambda c: True,
    ):
        chunks += 1
        board_cols = list(chunk.columns[:64])
        board_codes = chunk[board_cols].to_numpy(dtype=object)
        mf = chunk["MOVE_FROM"].to_numpy(dtype=object)
        mt = chunk["MOVE_TO"].to_numpy(dtype=object)
        from_idx = np.array([SQUARE_INDEX.get(str(s), -1) for s in mf])
        to_idx = np.array([SQUARE_INDEX.get(str(s), -1) for s in mt])
        valid = (from_idx >= 0) & (to_idx >= 0) & (from_idx != to_idx)
        n = len(chunk)
        rows = np.arange(n)
        origin = np.empty(n, dtype=object)
        dest = np.empty(n, dtype=object)
        valid_idx = valid
        origin[valid_idx] = board_codes[rows[valid_idx], from_idx[valid_idx]]
        dest[valid_idx] = board_codes[rows[valid_idx], to_idx[valid_idx]]
        valid &= (origin != "0") & (origin != "")
        valid &= ~((dest != "0") & (dest != "") & (np.char.startswith(origin.astype(str), "W") == np.char.startswith(dest.astype(str), "W")))
        # Exclude promotion targets: the label cannot identify Q/R/B/N.
        is_pawn = np.char.endswith(origin.astype(str), "P")
        back_rank = np.isin(to_idx, [0, 7, 56, 63])
        valid &= ~(is_pawn & back_rank)
        if not valid.any():
            continue

        valid_indices = np.flatnonzero(valid)
        expected = max(1, int(sample_size * len(chunk) / TOTAL_ROWS))
        take = min(expected, len(valid_indices))
        chosen = rng.choice(valid_indices, size=take, replace=False)
        sampled += take

        selected_codes = board_codes[chosen]
        features = np.zeros((take, 12, 64), dtype=np.uint8)
        for channel, code in enumerate(CODE_TO_CHANNEL):
            features[:, channel, :] = (selected_codes == code).astype(np.uint8)
        feature_blocks.append(features.reshape(take, -1))
        labels = from_idx[chosen] * 64 + to_idx[chosen]
        label_blocks.append(labels.astype(np.int32))
        board_frame = pd.DataFrame(selected_codes, columns=board_cols)
        groups = (pd.util.hash_pandas_object(board_frame, index=False).to_numpy(dtype=np.uint64) % 10).astype(np.uint8)
        group_blocks.append(groups)
        collected += take
        print(f"scanned chunk {chunks}: collected {collected:,}/{sample_size:,}", flush=True)
        if collected >= sample_size:
            break

    if not feature_blocks:
        raise RuntimeError("No valid training rows were collected")
    X = np.concatenate(feature_blocks)
    y = np.concatenate(label_blocks)
    groups = np.concatenate(group_blocks)
    return X[:sample_size], y[:sample_size], groups[:sample_size]


def top_k_accuracy(y_true: np.ndarray, probabilities: np.ndarray, classes: np.ndarray, k: int) -> float:
    """Top-k accuracy with probability columns mapped back to class labels."""
    if probabilities.shape[1] <= k:
        predictions = classes[np.argmax(probabilities, axis=1)]
        return float(np.mean(predictions == y_true))
    top_indices = np.argpartition(probabilities, -k, axis=1)[:, -k:]
    top_classes = classes[top_indices]
    return float(np.mean(np.any(top_classes == y_true[:, None], axis=1)))


def build_models() -> dict[str, object]:
    return {
        "decision_tree": DecisionTreeClassifier(
            max_depth=22, min_samples_leaf=3, random_state=RANDOM_SEED,
        ),
        "logistic_regression": SGDClassifier(
            loss="log_loss", max_iter=25, tol=1e-3, random_state=RANDOM_SEED, n_jobs=-1,
        ),
        # Compact forest: the 80-tree/full-depth variant was 65 MB and needed
        # ~38 s to cold-load, which is unacceptable on a playable level. This
        # configuration keeps comparable top-1 accuracy at ~12 MB and ~2.5 s.
        "random_forest": RandomForestClassifier(
            n_estimators=30, max_depth=18, min_samples_leaf=5,
            random_state=RANDOM_SEED, n_jobs=-1, class_weight=None,
        ),
        "gradient_boosting": HistGradientBoostingClassifier(
            max_iter=8, max_leaf_nodes=15, learning_rate=0.1,
            random_state=RANDOM_SEED,
        ),
        "mlp": MLPClassifier(
            hidden_layer_sizes=(256,), activation="relu", alpha=1e-4,
            batch_size=256, learning_rate_init=1e-3, max_iter=30,
            early_stopping=True, n_iter_no_change=3, random_state=RANDOM_SEED,
        ),
    }


def evaluate_model(name: str, model, X_test: np.ndarray, y_test: np.ndarray) -> dict:
    started = time.perf_counter()
    probabilities = model.predict_proba(X_test)
    inference_seconds = time.perf_counter() - started
    classes = np.asarray(model.classes_)
    predictions = classes[np.argmax(probabilities, axis=1)]
    present_labels = np.unique(y_test)
    metrics = {
        "top_1_accuracy": round(float(np.mean(predictions == y_test)), 4),
        "top_3_accuracy": round(top_k_accuracy(y_test, probabilities, classes, 3), 4),
        "top_5_accuracy": round(top_k_accuracy(y_test, probabilities, classes, 5), 4),
        "macro_f1": round(float(f1_score(y_test, predictions, average="macro", labels=present_labels, zero_division=0)), 4),
        "test_rows": int(len(y_test)),
        "inference_latency_ms_per_row": round(inference_seconds / len(y_test) * 1000, 4),
        "classes_seen_in_training": int(len(getattr(model, "classes_", []))),
    }
    path = MODEL_DIR / f"{name}.joblib"
    joblib.dump(model, path, compress=3)
    metrics["model_size_kb"] = round(path.stat().st_size / 1024, 1)
    return metrics


def save_db_records(name: str, metrics: dict, split: dict, run_id: str) -> None:
    db = SessionLocal()
    try:
        model = ModelVersion(
            name=f"{name}_{run_id}",
            algorithm=name,
            path=str(MODEL_DIR / f"{name}.joblib"),
            metrics=metrics,
            notes=(
                "Board-to-move class prior trained on CHESS_DATA.csv. "
                "No side-to-move or outcome label is available in the source data."
            ),
            is_active=True,
        )
        db.add(model)
        db.flush()
        db.add(TrainingHistory(
            model_version_id=model.id,
            dataset_rows=split["dataset_rows"],
            train_rows=split["train_rows"],
            validation_rows=split["validation_rows"],
            test_rows=split["test_rows"],
            params={"seed": RANDOM_SEED, "split": "board-position-hash modulo 10"},
            metrics=metrics,
        ))
        db.commit()
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample-size", type=int, default=60_000)
    parser.add_argument("--skip-db", action="store_true")
    args = parser.parse_args()

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    started = time.time()
    print(f"Loading {args.sample_size:,} sampled rows from {CSV}...", flush=True)
    X, y, groups = load_sample(args.sample_size)
    split_mask_train = groups <= 7
    split_mask_val = groups == 8
    split_mask_test = groups == 9
    X_train, y_train = X[split_mask_train], y[split_mask_train]
    X_val, y_val = X[split_mask_val], y[split_mask_val]
    X_test, y_test = X[split_mask_test], y[split_mask_test]
    split = {
        "dataset_rows": TOTAL_ROWS,
        "sampled_rows": int(len(y)),
        "train_rows": int(len(y_train)),
        "validation_rows": int(len(y_val)),
        "test_rows": int(len(y_test)),
        "strategy": "exact board-position hash modulo 10 (0-7 train, 8 validation, 9 test)",
        "random_seed": RANDOM_SEED,
    }
    print(f"split: {split}", flush=True)
    np.savez_compressed(
        PROCESSED_DIR / "policy_sample.npz",
        X=X, y=y, groups=groups,
    )

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    results = {}
    for name, model in build_models().items():
        print(f"training {name}...", flush=True)
        model_started = time.time()
        try:
            fit_X, fit_y = X_train, y_train
            if name == "gradient_boosting":
                # HistGradientBoosting fits one tree per class per iteration.
                # Fitting all 1,743 observed labels is not deployable for a game
                # level, so this model is constrained to the 50 most common moves.
                # The test set remains the full label set and therefore penalizes
                # every rare move the model cannot represent.
                counts = Counter(y_train.tolist())
                top_labels = [label for label, _ in counts.most_common(50)]
                keep = np.isin(y_train, top_labels)
                fit_X, fit_y = X_train[keep][:15_000], y_train[keep][:15_000]
            model.fit(fit_X, fit_y)
            metrics = evaluate_model(name, model, X_test, y_test)
            metrics["train_seconds"] = round(time.time() - model_started, 1)
            if len(y_val):
                val_proba = model.predict_proba(X_val)
                val_classes = np.asarray(model.classes_)
                metrics["validation_top_1"] = round(float(np.mean(val_classes[np.argmax(val_proba, axis=1)] == y_val)), 4)
            results[name] = metrics
            if not args.skip_db:
                save_db_records(name, metrics, split, run_id)
            print(f"{name}: {metrics}", flush=True)
        except Exception as exc:
            results[name] = {"error": f"{type(exc).__name__}: {exc}", "train_seconds": round(time.time() - model_started, 1)}
            print(f"{name} FAILED: {exc}", flush=True)

    metadata = {
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": "CHESS_DATA.csv",
        "feature_encoding": "12 binary piece planes x 64 squares = 768 features",
        "target_encoding": "64*from_square + to_square (4096 classes; promotions excluded)",
        "split": split,
        "limitations": [
            "No side-to-move, castling, en-passant, game ID, result, or promotion metadata exists.",
            "Exact positions are grouped, but near-identical one-move-apart positions can still cross splits.",
            "Models predict a move prior; legality and game rules remain owned by python-chess.",
            "The supplied data has no outcomes, so these models are not win-probability models.",
            "Gradient boosting is constrained to the 50 most frequent move classes for deployable latency.",
        ],
        "models": results,
        "elapsed_seconds": round(time.time() - started, 1),
    }
    (MODEL_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (REPORT_DIR / "model_comparison.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    lines = [
        "# Experiment A: Move-Policy Model Comparison", "",
        f"Run: `{run_id}`  ",
        f"Sample: **{len(y):,}** rows; train/validation/test **{len(y_train):,}/{len(y_val):,}/{len(y_test):,}**  ",
        f"Dataset rows available: **{TOTAL_ROWS:,}**  ",
        f"Elapsed: **{time.time() - started:.1f}s**", "",
        "| Model | Top-1 | Top-3 | Top-5 | Macro F1 | Latency ms/row | Size KB |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, metrics in results.items():
        if "error" in metrics:
            lines.append(f"| {name} | failed | | | | | |")
        else:
            lines.append(
                f"| {name} | {metrics['top_1_accuracy']:.4f} | {metrics['top_3_accuracy']:.4f} | "
                f"{metrics['top_5_accuracy']:.4f} | {metrics['macro_f1']:.4f} | "
                f"{metrics['inference_latency_ms_per_row']:.4f} | {metrics['model_size_kb']:.1f} |"
            )
    lines += [
        "", "## Methodology and limitations", "",
        "- Symmetric 12-plane board encoding; no side-to-move feature because it is absent from the dataset.",
        "- Exact-position group split prevents identical boards from leaking across train/test.",
        "- Near-duplicate positions are not grouped because the CSV has no game identifiers or history.",
        "- Promotion targets are excluded; a from/to label cannot identify the promoted piece.",
        "- Gradient boosting is constrained to the 50 most frequent move classes; its metrics count all misses.",
        "- Accuracy is a move-prediction metric, not a chess strength or win-probability metric.",
        "- Full measurements are in `experiments/model_comparison.json`.",
    ]
    (REPORT_DIR / "MODEL_COMPARISON.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote models and reports in {time.time() - started:.1f}s", flush=True)


if __name__ == "__main__":
    seed_database()
    main()
