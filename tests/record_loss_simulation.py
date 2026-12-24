r"""The record-loss harness with a SIMULATED device, for rehearsal without root.

    .venv/bin/python -m tests.record_loss_simulation [CASE] [ROUNDS] [EXECUTIONS]

Real: the protocol, Redis in Docker, the provider, its ledger, kill, restart,
recovery and classification. Simulated: only the device. While "armed", Redis
runs with ``appendfsync no``, so ``WAITAOF`` fails, and the remount puts back the
append-only files as they were at the switch. **This says nothing about
dm-flakey or ext4**, and Redis keeps accepting writes, which it does not do for
long on a failing disk. For the same reason Redis's persistence status stays "ok"
here forever, so this says nothing about the status check's result either.

CASES: stress (ROUNDS is then the number of cycles, and no protocol runs), normal,
not-armed (the switch does nothing), survives (the device claims to fail but keeps
the record).
"""

from __future__ import annotations

import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from experiments import record_loss as cell


class SimulatedDevice:
    def __init__(self, case: str = "normal") -> None:
        self.case, self.top, self.armed, self.block = case, None, False, "?"

    def build(self) -> dict:
        self.top = Path(tempfile.mkdtemp(prefix="record-loss-sim-"))
        (self.top / "redis").mkdir()
        self.armed = False
        return {"mountpoint": str(self.top), "device": "simulated"}

    def write(self, marker: str) -> str:
        if self.armed:
            return "EIO"
        self.block = marker
        return "written"

    def arm(self) -> dict:
        before = self.write("A")
        if self.case != "not-armed":
            subprocess.run(["docker", "exec", cell.CONTAINER, "redis-cli", "CONFIG", "SET",
                            "appendfsync", "no"], check=True, capture_output=True)
            shutil.copytree(self.top / "redis", self.top / "at-switch")
            self.armed = True
        return {"before": before, "after": self.write("B")}

    def sham(self) -> dict:
        return {"before": self.write("A"), "after": self.write("B")}

    def probe(self) -> dict:
        return {"probe": self.write("C")}

    def cycle(self) -> dict:
        if self.armed and self.case != "survives":
            shutil.rmtree(self.top / "redis" / "appendonlydir")
            shutil.copytree(self.top / "at-switch" / "appendonlydir",
                            self.top / "redis" / "appendonlydir")
        self.armed = False
        block = self.block
        return {"block": block, "restored": self.write("D"), "held_by": ["simulated"]}

    def remove(self) -> dict:
        subprocess.run(["docker", "rm", "-f", cell.CONTAINER], capture_output=True)
        if self.top is not None:
            shutil.rmtree(self.top)
            self.top = None
        return {"left": [], "held_by": ["simulated"]}


def main() -> int:
    case = sys.argv[1] if len(sys.argv) > 1 else "normal"
    rounds, executions = (int(v) for v in (*sys.argv[2:4], 1, 1)[:2])
    root = cell.SCRATCH / f"rehearsal-{case}-{time.time_ns()}"
    if case == "stress":
        done = asyncio.run(cell.stress(SimulatedDevice(), root, cycles=rounds, manifest={}))
    else:
        done = asyncio.run(cell.session(SimulatedDevice(case), root, mode="rehearsal",
                                        rounds=rounds, executions=executions, manifest={}))
    print(f"files: {root}")
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
