r"""The privileged half of the record-loss cell. Run by the author with sudo.

    sudo /usr/bin/python3 -I -B scripts/record_loss_device.py smoke
    sudo /usr/bin/python3 -I -B scripts/record_loss_device.py collect

Root is needed to build, fail, remount and remove one loop-backed test device,
and for nothing else. So this file does only that. It starts the harness as the
user who called sudo, without root, and answers six fixed words from it over a
private socket pair. The words take no arguments, so the harness cannot name a
device, a path or a command.

    build    a new 128 MiB file, loop device, dm-flakey device, ext4, mount
    arm      settle the filesystem, write probe A, FAIL every write, write probe B
    sham     the same steps, with the device left passing every write
    probe    write probe C
    cycle    unmount, stop failing writes, read the probe block, probe D, remount
    remove   take everything down again

Every privileged command is issued by ``control_record_loss.py``, the script
whose controls passed on 2026-12-22, including its checks that the device leads
back to our own file. Its SHA-256 is pinned below: root runs those exact bytes
or nothing. It also keeps that script's device, directory and container names,
so the two cannot run at once and its leftover check covers both.

Exit status: the harness's own, 1 if anything was left behind, 2 if refused.
"""

from __future__ import annotations

import hashlib
import json
import os
import pwd
import signal
import socket
import subprocess
import sys
import types
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CONTROL = REPO / "scripts" / "control_record_loss.py"
CONTROL_SHA256 = "4445d4b0c73605e811c76977bfacba29d73392af67c700780a181162400123aa"
MODES = ("smoke", "collect")


def load_control(path: Path = CONTROL) -> types.ModuleType:
    """The control script as a module, if it is byte-for-byte the one that passed."""
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != CONTROL_SHA256:
        raise SystemExit(f"REFUSED: {path} is not the version whose controls passed")
    module = types.ModuleType("control_record_loss")
    module.__file__ = str(path)
    exec(compile(source, str(path), "exec", dont_inherit=True), module.__dict__)
    module.LOG_DIR = REPO / ".scratch" / "phase-97"
    return module


class DeviceServer:
    """Answers the six words. One device at a time."""

    def __init__(self, ctl: types.ModuleType, uid: int, gid: int) -> None:
        self.ctl, self.uid, self.gid = ctl, uid, gid
        self.rig = None

    def answer(self, word: str) -> dict:
        actions = {"build": self.build, "arm": lambda: self.switch(True),
                   "sham": lambda: self.switch(False), "probe": self.probe,
                   "cycle": self.cycle, "remove": self.remove}
        if word not in actions:
            return {"error": "unknown word"}
        if (self.rig is None) != (word == "build") and word != "remove":
            return {"error": f"{word}: wrong order"}
        try:
            return actions[word]()
        except Exception as error:  # noqa: BLE001 -- the harness decides what it means
            self.ctl.log(f"  {word} failed: {type(error).__name__}: {error}")
            return {"error": f"{word}: {type(error).__name__}: {error}"}

    def build(self) -> dict:
        self.rig = self.ctl.Rig()  # kept even if build() fails, so remove() can undo it
        self.rig.build()
        self.rig.container = True  # the harness creates it; removal is ours
        os.chmod(self.rig.work, 0o711)  # let the harness reach the mount, not list it
        os.chown(self.rig.mountpoint / "redis", self.uid, self.gid)
        return {"mountpoint": str(self.rig.mountpoint),
                "device": self.ctl.device_number(self.ctl.DM_PATH)}

    def switch(self, armed: bool) -> dict:
        self.ctl.run("settle our filesystem only, so nothing older is pending",
                     "sync", "-f", str(self.rig.mountpoint))
        before = self.ctl.probe_write("A")
        self.rig.switch(armed=armed)
        return {"before": before, "after": self.ctl.probe_write("B")}

    def probe(self) -> dict:
        return {"probe": self.ctl.probe_write("C")}

    def cycle(self) -> dict:
        self.rig.unmount()
        self.rig.switch(armed=False)
        block = self.ctl.probe_read()
        restored = self.ctl.probe_write("D")
        self.rig.mount()
        return {"block": block, "restored": restored}

    def remove(self) -> dict:
        left = self.rig.remove() if self.rig is not None else []
        if not left:
            self.rig = None
        return {"left": left}


def serve(server: DeviceServer, channel: socket.socket, interrupted) -> None:
    """Answer one line at a time until the harness closes its end."""
    channel.settimeout(1.0)
    pending = b""
    while not interrupted():
        try:
            data = channel.recv(4096)
        except TimeoutError:
            continue
        except OSError:
            return
        if not data:
            return
        pending += data
        while b"\n" in pending:
            line, pending = pending.split(b"\n", 1)
            reply = server.answer(line.decode("ascii", "replace"))
            try:
                channel.sendall(json.dumps(reply).encode() + b"\n")
            except OSError:
                return


def caller() -> pwd.struct_passwd:
    """The ordinary user who called sudo; the harness runs as this user."""
    try:
        user = pwd.getpwuid(int(os.environ.get("SUDO_UID", "")))
    except (ValueError, KeyError):
        raise SystemExit("REFUSED: run this with sudo from your own account") from None
    if user.pw_uid == 0:
        raise SystemExit("REFUSED: the harness must not run as root")
    return user


def start_harness(mode: str, user: pwd.struct_passwd, fd: int, log: Path
                  ) -> subprocess.Popen:
    return subprocess.Popen(
        [str(REPO / ".venv" / "bin" / "python"), "-m", "experiments.record_loss",
         mode, "--device-fd", str(fd), "--device-log", str(log)],
        cwd=REPO, pass_fds=[fd], user=user.pw_uid, group=user.pw_gid,
        extra_groups=os.getgrouplist(user.pw_name, user.pw_gid), umask=0o022,
        env={"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": user.pw_dir,
             "USER": user.pw_name, "LC_ALL": "C.UTF-8"})


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in MODES:
        print(f"usage: record_loss_device.py {'|'.join(MODES)}")
        return 2
    if os.geteuid() != 0:
        print("REFUSED: root is needed. Nothing was created.\n"
              f"Run: sudo /usr/bin/python3 -I -B {Path(__file__).resolve()} {sys.argv[1]}")
        return 2
    user = caller()
    ctl = load_control()
    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT):
        signal.signal(number, ctl.on_signal)
    try:
        log = ctl.open_log()
        ctl.preflight()
    except (ctl.Refused, ctl.ControlError, OSError) as error:
        ctl.log(f"REFUSED: {error}\nNothing was created except the log.")
        return 2

    server = DeviceServer(ctl, user.pw_uid, user.pw_gid)
    harness, status, unload = None, 1, False
    ours, theirs = socket.socketpair()
    try:
        if not Path("/sys/module/dm_flakey").exists():
            unload = True
            ctl.run("load the kernel's fault-injection target; unloaded at the end",
                    "modprobe", "dm-flakey")
        harness = start_harness(sys.argv[1], user, theirs.fileno(), log)
        theirs.close()
        serve(server, ours, lambda: ctl._interrupted)
    except Exception as error:  # noqa: BLE001 -- cleanup must still run
        ctl.log(f"stopped: {type(error).__name__}: {error}")
    finally:
        ours.close()  # a harness still waiting for an answer gets an error, not a hang
        if harness is not None:
            try:
                status = harness.wait(timeout=60)
            except subprocess.TimeoutExpired:
                harness.kill()
                harness.wait()
        left = server.remove()["left"]
        if unload and Path("/sys/module/dm_flakey").exists():
            try:
                ctl.run("unload the module this script loaded", "modprobe", "-r",
                        "dm-flakey", critical=True)
            except ctl.ControlError:
                left.append("kernel module dm_flakey")
        ctl.log("cleanup: " + ("complete" if not left else
                               "INCOMPLETE, left behind: " + "; ".join(left)))
        ctl.log(f"device log: {log}")
    return status if not left else 1


if __name__ == "__main__":
    sys.exit(main())
