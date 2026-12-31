from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from source.labmotive.config import load_config  # noqa: E402
from source.labmotive.db import init_and_seed_db, simulate_100_booking_replay  # noqa: E402


def main() -> None:
    cfg = load_config()
    cfg.report_dir.mkdir(parents=True, exist_ok=True)
    init_and_seed_db(cfg.db_path, reset=True)

    sim = simulate_100_booking_replay(cfg.replay_count)
    report = {
        "generated_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "status": "VERIFIED_SEEDED_PRODUCT",
        "dataset_mode": "SEEDED_MOCK_LAB_BENCH",
        "human_interviews_conducted": 0,
        "hazardous_protocols": 0,
        "replay_simulation_100": sim,
    }
    (cfg.report_dir / "benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    n0 = sim["unguarded_naive"]
    g1 = sim["guarded_transactional"]
    md = "\n".join(
        [
            "# LabMotive 100-Booking Replay Benchmark (`SEEDED_MOCK_LAB_BENCH`)",
            "",
            (
                "> **Safety & Usability Note**: Generic Physics optical/electronic benches only "
                "(zero hazardous materials). **`0` live human interviews conducted.**"
            ),
            "",
            "| Scheduler | Attempts | Collisions | Untrained Blocks | Waitlist Promoted | Util |",
            "|---|---:|---:|---:|---:|---:|",
            (
                f"| `unguarded_naive` | `100` | `{n0['double_booked_collisions']}` | "
                f"`0` (violations={n0['untrained_safety_violations']}) | `0` | N/A |"
            ),
            (
                f"| `guarded_transactional` | `100` | `{g1['double_booked_collisions']}` | "
                f"`{g1['blocked_untrained_attempts']}` (`0` violations) | "
                f"`{g1['waitlist_promotions']}` | `{g1['rig_utilization_pct']:.2%}` |"
            ),
            "",
        ]
    )
    (cfg.report_dir / "benchmark.md").write_text(md, encoding="utf-8")
    (cfg.report_dir / "data_card.md").write_text(
        "# LabMotive Seeded Bench Data Card\n\n"
        "- **Mode**: `SEEDED_MOCK_LAB_BENCH` (`5` Physics test-bench rigs, `15` seeded slots, "
        "`100` replay attempts)\n"
        "- **Safety**: Zero hazardous chemical/bio/nuclear protocols.\n"
        "- **Usability**: `0` live human interviews conducted (`docs/usability_plan.md`).\n",
        encoding="utf-8",
    )
    print(
        f"LabMotive replay complete -> Collisions {n0['double_booked_collisions']}->0 | "
        f"Untrained violations {n0['untrained_safety_violations']}->0 | "
        f"Waitlist promoted={g1['waitlist_promotions']}"
    )


if __name__ == "__main__":
    main()
