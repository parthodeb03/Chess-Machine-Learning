"""Train and evaluate the optional PyTorch move-policy network.

Run after the sample has been prepared by backend.machine_learning.train_models:

    .venv/Scripts/python.exe scripts/train_torch_policy.py
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import torch
from sklearn.metrics import f1_score
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from backend.database.session import SessionLocal
from backend.machine_learning.torch_policy import OUTPUT_CLASSES, PolicyNet, TorchPolicyModel
from backend.machine_learning.train_models import MODEL_DIR, RANDOM_SEED, top_k_accuracy
from backend.models.models import ModelVersion, TrainingHistory
from backend.seed import seed_database

PROCESSED = Path("dataset/processed/policy_sample.npz")
REPORT = Path("experiments/TORCH_POLICY.md")
MODEL_PATH = MODEL_DIR / "pytorch_policy.pt"
EPOCHS = 24
BATCH_SIZE = 512


def main() -> None:
    if not PROCESSED.exists():
        raise SystemExit("Run backend.machine_learning.train_models first.")
    torch.manual_seed(RANDOM_SEED)
    np.random.seed(RANDOM_SEED)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    data = np.load(PROCESSED)
    X, y, groups = data["X"], data["y"], data["groups"]
    X_train, y_train = X[groups <= 7], y[groups <= 7]
    X_val, y_val = X[groups == 8], y[groups == 8]
    X_test, y_test = X[groups == 9], y[groups == 9]

    train_ds = TensorDataset(
        torch.from_numpy(X_train.astype(np.float32)),
        torch.from_numpy(y_train.astype(np.int64)),
    )
    loader = DataLoader(train_ds, batch_size=BATCH_SIZE, shuffle=True)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = PolicyNet().to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    loss_fn = nn.CrossEntropyLoss(label_smoothing=0.02)

    started = time.time()
    history = []
    for epoch in range(1, EPOCHS + 1):
        model.train()
        total_loss = 0.0
        seen = 0
        for batch_x, batch_y in loader:
            batch_x, batch_y = batch_x.to(device), batch_y.to(device)
            optimizer.zero_grad(set_to_none=True)
            logits = model(batch_x)
            loss = loss_fn(logits, batch_y)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item()) * len(batch_y)
            seen += len(batch_y)
        train_loss = total_loss / max(1, seen)

        model.eval()
        with torch.no_grad():
            val_logits = model(torch.from_numpy(X_val.astype(np.float32)).to(device))
            val_pred = val_logits.argmax(dim=1).cpu().numpy()
        val_top1 = float(np.mean(val_pred == y_val))
        history.append({"epoch": epoch, "train_loss": round(train_loss, 4), "val_top1": round(val_top1, 4)})
        print(f"epoch {epoch:02d} loss {train_loss:.4f} val_top1 {val_top1:.4f}", flush=True)

    infer_started = time.perf_counter()
    adapter = TorchPolicyModel(model)
    probabilities = adapter.predict_proba(X_test.astype(np.float32))
    inference_s = time.perf_counter() - infer_started
    classes = np.arange(OUTPUT_CLASSES)
    predictions = probabilities.argmax(axis=1)
    metrics = {
        "top_1_accuracy": round(float(np.mean(predictions == y_test)), 4),
        "top_3_accuracy": round(top_k_accuracy(y_test, probabilities, classes, 3), 4),
        "top_5_accuracy": round(top_k_accuracy(y_test, probabilities, classes, 5), 4),
        "macro_f1": round(float(f1_score(y_test, predictions, average="macro", labels=np.unique(y_test), zero_division=0)), 4),
        "test_rows": int(len(y_test)),
        "inference_latency_ms_per_row": round(inference_s / len(y_test) * 1000, 4),
        "parameters": int(sum(p.numel() for p in model.parameters())),
        "epochs": EPOCHS,
        "train_seconds": round(time.time() - started, 1),
        "device": str(device),
    }

    checkpoint = {
        "architecture": "mlp-768-512-512-4096",
        "state_dict": model.state_dict(),
        "metrics": metrics,
        "feature_encoding": "12 binary piece planes x 64 = 768",
        "target_encoding": "64*from + to (4096 classes; promotions excluded)",
    }
    torch.save(checkpoint, MODEL_PATH)
    metrics["model_size_kb"] = round(MODEL_PATH.stat().st_size / 1024, 1)

    metadata_path = MODEL_DIR / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    metadata.setdefault("models", {})["pytorch_policy"] = metrics
    metadata["pytorch"] = {
        "architecture": "768 -> 512 -> 512 -> 4096 MLP",
        "device": str(device),
        "epochs": EPOCHS,
        "history": history,
        "note": "Board-to-move prior only; legality is enforced by python-chess.",
    }
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (MODEL_DIR / "pytorch_metrics.json").write_text(json.dumps(metadata["pytorch"], indent=2), encoding="utf-8")

    REPORT.write_text(
        "\n".join([
            "# Experiment B: PyTorch Move-Policy Network",
            "",
            f"Device: **{device}**  ",
            f"Architecture: **768 → 512 → 512 → 4096**  ",
            f"Parameters: **{metrics['parameters']:,}**  ",
            f"Training rows: **{len(y_train):,}** · validation: **{len(y_val):,}** · test: **{len(y_test):,}**",
            "",
            "| Metric | Value |",
            "|---|---:|",
            f"| Top-1 | {metrics['top_1_accuracy']:.2%} |",
            f"| Top-3 | {metrics['top_3_accuracy']:.2%} |",
            f"| Top-5 | {metrics['top_5_accuracy']:.2%} |",
            f"| Macro F1 | {metrics['macro_f1']:.4f} |",
            f"| Test latency | {metrics['inference_latency_ms_per_row']:.2f} ms/position |",
            f"| Artifact size | {metrics['model_size_kb'] / 1024:.1f} MB |",
            "",
            "The network is a candidate prior for Levels 7–8. It is not a value network and",
            "does not predict game outcomes; the supplied dataset has no result labels.",
            "",
        ]),
        encoding="utf-8",
    )

    seed_database()
    db = SessionLocal()
    try:
        row = ModelVersion(
            name="pytorch_policy_v1",
            algorithm="pytorch_policy",
            path=str(MODEL_PATH),
            metrics=metrics,
            notes="PyTorch MLP board-to-move prior; no outcome labels, no rule authority.",
            is_active=True,
        )
        db.add(row)
        db.flush()
        db.add(TrainingHistory(
            model_version_id=row.id,
            dataset_rows=2_632_753,
            train_rows=len(y_train),
            validation_rows=len(y_val),
            test_rows=len(y_test),
            params={"seed": RANDOM_SEED, "split": "board-position-hash modulo 10", "epochs": EPOCHS},
            metrics=metrics,
        ))
        db.commit()
    finally:
        db.close()

    print(json.dumps(metrics, indent=2), flush=True)


if __name__ == "__main__":
    main()
