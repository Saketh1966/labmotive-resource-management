from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = REPO_ROOT / "config" / "default.yaml"


@dataclass(frozen=True)
class LabMotiveConfig:
    db_path: Path
    report_dir: Path
    replay_count: int


def load_config(config_path: Path | None = None) -> LabMotiveConfig:
    cfg_path = config_path or DEFAULT_CONFIG_PATH
    data: dict[str, Any] = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    proj = data["project"]
    sim = data["simulation"]
    return LabMotiveConfig(
        db_path=REPO_ROOT / proj["db_path"],
        report_dir=REPO_ROOT / proj["report_dir"],
        replay_count=int(sim["replay_bookings_count"]),
    )
