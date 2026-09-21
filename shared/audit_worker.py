"""Isolated audit worker; parent enforces a wall-clock limit and retains checkpoints."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "skills/audit-orchestrator/scripts"))
from orchestrator import run_audit
from shared.run_store import atomic_json, read_json


class FileCancellation:
    def __init__(self, path):
        self.path = path

    def is_set(self):
        return self.path.exists()


def main():
    directory = Path(sys.argv[1]).resolve()
    run = read_json(directory / "run.json")
    config = run["configuration"]
    callbacks = dict(cancel_event=FileCancellation(directory/"cancel"),
        checkpoint=lambda data: atomic_json(directory/"report.json", data),
        progress=lambda data: atomic_json(directory/"progress.json", data))
    if run.get("fixture"):
        sys.path.insert(0, str(ROOT / "scripts"))
        from demo_audit import generate
        generate(run["fixture"], config["render"], **callbacks)
    else:
        run_audit(**config, **callbacks)


if __name__ == "__main__":
    main()
