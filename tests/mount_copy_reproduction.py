r"""The failure that stopped the first record-loss collection, without root.

    unshare --user --map-root-user --mount .venv/bin/python -m tests.mount_copy_reproduction

A second process gets its own copy of a mounted filesystem, as a systemd service
with ``PrivateMounts=yes`` does. ``umount`` then removes our mount and leaves the
copy. The real unmount and removal code of the device script runs against that.

Real: the mounts, the mount namespaces, ``umount``, ``rmdir``, the copy, and the
code of both ``Rig`` classes. Replaced: the block device. The filesystem is a tmpfs,
so the "open count" is whether the kernel has destroyed it, which inotify reports
(``IN_UNMOUNT``). ``docker``, ``dmsetup`` and ``losetup`` are never run.
**It says nothing about dm-flakey or ext4.** The stress run covers those.

Prints one JSON object: what each case did.
"""

from __future__ import annotations

import ctypes
import json
import os
import select
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from scripts import record_loss_device as helper

IN_UNMOUNT = 0x2000
LIBC = ctypes.CDLL(None, use_errno=True)
SLEEP = time.sleep


class Bench:
    """One tmpfs in a ``Rig`` of the class under test."""

    def __init__(self, old: bool) -> None:
        self.ctl = helper.load_control()
        self.real_run, self.real_wait = self.ctl.run, self.ctl.wait_until
        self.ctl.log = lambda text, **_: None  # stdout is for the result
        self.ctl.run = self.run
        # The code under test asks for 20 seconds. Two are enough here.
        self.ctl.wait_until = lambda what, condition, seconds: self.real_wait(
            what, condition, min(seconds, 2))
        time.sleep = lambda seconds: SLEEP(min(seconds, 0.05))
        rig_class = self.ctl.Rig.__mro__[1] if old else self.ctl.Rig
        self.rig = rig = rig_class()
        rig.work = Path(tempfile.mkdtemp(prefix="mount-copy-"))
        rig.mountpoint.mkdir()
        rig.backing.touch()
        self.node = rig.work.parent / f"{rig.work.name}.node"  # stands for DM_PATH
        self.node.touch()
        self.ctl.DM_PATH, rig.dm_created = str(self.node), True
        self.ctl.device_number = lambda path: self.number
        self.mount()

    def mount(self) -> None:
        subprocess.run(["mount", "-t", "tmpfs", "tmpfs", str(self.rig.mountpoint)],
                       check=True)
        self.number = self.ctl.mounted_device(self.rig.mountpoint)
        content = self.rig.mountpoint / "content"
        content.write_text("x")
        self.destroyed = False
        self.watch = LIBC.inotify_init1(os.O_NONBLOCK)
        assert LIBC.inotify_add_watch(self.watch, str(content).encode(), IN_UNMOUNT) >= 0

    def is_destroyed(self) -> bool:
        if not self.destroyed and select.select([self.watch], [], [], 0)[0]:
            mask = struct.unpack("iIII", os.read(self.watch, 4096)[:16])[1]
            self.destroyed = bool(mask & IN_UNMOUNT)
        return self.destroyed

    def run(self, why, *argv, critical=False, check=True, **_):
        if argv[0] == "umount":
            return self.real_run(why, *argv, critical=critical, check=check)
        out, code = "", 0
        if argv[:2] == ("dmsetup", "info"):
            out = "0" if self.is_destroyed() else "1"
        elif argv[:2] == ("dmsetup", "remove"):
            code = 0 if self.is_destroyed() else 1
            if code == 0:
                self.node.unlink()
        return subprocess.CompletedProcess(argv, code, out + "\n", "")

    def outcome(self, step) -> str:
        try:
            left = step()
        except self.ctl.ControlError as error:
            return f"failed: {error}"
        return f"left behind: {left}" if left else "ok"


def case(old: bool, *, copy: bool = True, open_file: bool = False,
         interrupted: bool = False, step: str = "unmount") -> dict:
    bench = Bench(old)
    holder = helper.copy_mounts(bench.ctl) if copy else None
    handle = None
    if open_file:
        handle = open(f"/proc/{holder.pid}/root{bench.rig.mountpoint}/content")
    if interrupted:
        bench.ctl._interrupted = "SIGINT"
    result = bench.outcome(getattr(bench.rig, step))
    seen = {"result": result, "destroyed": bench.is_destroyed(),
            "mounted_here": bench.ctl.mounted_device(bench.rig.mountpoint) is not None,
            "copy_alive": holder is not None and holder.poll() is None,
            "held_by_the_copy": holder is not None and any(
                f"({holder.pid})" in name for name in getattr(bench.rig, "held_by", []))}
    if handle is not None:
        handle.close()
    if holder is not None:
        holder.kill()
        holder.wait()
    return seen


def stress(old: bool) -> dict:
    """The stress run's own server: build, cycle and remove, twice."""
    seen = []
    for _ in range(2):
        bench = Bench(old)
        rig, ctl = bench.rig, bench.ctl
        rig.build = lambda: (rig.mountpoint / "redis").mkdir()
        rig.switch, rig.mount = (lambda armed: None), bench.mount
        ctl.Rig, ctl.probe_write, ctl.probe_read = (
            lambda: rig), (lambda marker: "written"), (lambda: "A")
        server = helper.StressServer(ctl, os.getuid(), os.getgid())
        server.patience = 0.2
        replies = [server.answer("build"), server.answer("cycle")]
        alive = [process.poll() is None for process in server.copies]
        if not old:
            replies.append(server.answer("remove"))
        for process in server.copies:
            process.kill()
            process.wait()
        seen.append({"replies": replies, "copies_alive_before_removal": alive})
    return seen


def main() -> int:
    subprocess.run(["mount", "-t", "tmpfs", "tmpfs", tempfile.gettempdir()], check=True)
    print(json.dumps({
        "old, no copy": case(True, copy=False),
        "old, copy": case(True),
        "old, copy, remove": case(True, step="remove"),
        "new, no copy": case(False, copy=False),
        "new, copy": case(False),
        "new, copy, remove": case(False, step="remove"),
        "new, copy, remove after an interrupt": case(False, step="remove",
                                                     interrupted=True),
        "new, open file in the copy": case(False, open_file=True),
        "new, open file in the copy, remove": case(False, open_file=True, step="remove"),
        "old, stress": stress(True),
        "new, stress": stress(False),
    }, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
