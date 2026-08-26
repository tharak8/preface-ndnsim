"""Structured logging: one JSON line per run recording config hash, seed, and
summary metrics, so any reported number can be traced back to exactly the
config+seed that produced it (Part 4: "Logging")."""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict
from pathlib import Path

from .config import SimConfig

_SUMMARY_KEYS = ("SAT", "HR", "RToF", "mean_energy", "fallback_events")


def config_hash(cfg: SimConfig) -> str:
    payload = json.dumps(asdict(cfg), sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:12]


def log_run(log_path: str | Path, *, cfg: SimConfig, seed: int, policy_name: str,
            experiment: str, result: dict) -> None:
    record = {
        "ts": time.time(),
        "experiment": experiment,
        "config_hash": config_hash(cfg),
        "seed": seed,
        "policy": policy_name,
        "summary": {k: result[k] for k in _SUMMARY_KEYS if k in result},
    }
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(record) + "\n")
