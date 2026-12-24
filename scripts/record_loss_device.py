r"""The privileged half of the record-loss cell. Run by the author with sudo.

    sudo /usr/bin/python3 -I -B scripts/record_loss_device.py stress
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

The device is the ``Rig`` of ``control_record_loss.py``, the script whose controls
passed on 2026-12-22, including its checks that the device leads back to our own
file. Its SHA-256 is pinned below: root runs those exact bytes or nothing. It also
keeps that script's device, directory and container names, so the two cannot run
at once and its leftover check covers both.

One step is replaced here: unmounting (:func:`rig_that_lets_go`). A service that
starts while our filesystem is mounted can receive its own copy of the mount.
Our ``umount`` does not reach that copy, and the copy keeps the device open. That
stopped the collection of 2026-12-22. Removing the empty mountpoint directory
detaches every copy. The device must still reach an open count of 0, or the step
fails as before.

``stress`` repeats the device steps with such a copy present every time. It runs
no protocol.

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
import time
import types
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CONTROL = REPO / "scripts" / "control_record_loss.py"
CONTROL_SHA256 = "4445d4b0c73605e811c76977bfacba29d73392af67c700780a181162400123aa"
MODES = ("stress", "smoke", "collect")


def load_control(path: Path = CONTROL) -> types.ModuleType:
    """The control script as a module, if it is byte-for-byte the one that passed."""
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != CONTROL_SHA256:
        raise SystemExit(f"REFUSED: {path} is not the version whose controls passed")
    module = types.ModuleType("control_record_loss")
    module.__file__ = str(path)
    exec(compile(source, str(path), "exec", dont_inherit=True), module.__dict__)
    module.LOG_DIR = REPO / ".scratch" / "phase-104"
    module.Rig = rig_that_lets_go(module)
    return module


def holders(ctl: types.ModuleType) -> list[str]:
    """Processes that have our device mounted, in whatever mount namespace."""
    number, found = ctl.device_number(ctl.DM_PATH), []
    for table in Path("/proc").glob("[0-9]*/mountinfo"):
        try:
            lines = table.read_text(encoding="utf-8", errors="replace").splitlines()
            if any(line.split()[2] == number for line in lines):
                name = (table.parent / "comm").read_text(errors="replace").strip()
                found.append(f"{name} ({table.parent.name})")
        except OSError:  # it ended while we looked, or it has no mounts
            continue
    return sorted(found)


def rig_that_lets_go(ctl: types.ModuleType) -> type:
    """The pinned Rig, with an unmount that also reaches copies of the mount."""

    class Rig(ctl.Rig):
        #: Seconds to let the device close by itself before copies are detached.
        #: Only the stress run sets it, to show that waiting does not help.
        patience = 0.0

        def __init__(self) -> None:
            super().__init__()
            #: Who still had the device mounted after our last unmount.
            self.held_by: list[str] = []

        def unmount(self) -> None:
            """Unmount, detach copies, and still require that nobody holds the device.

            The open count of 0 is the pinned script's own condition, with its own
            time limit. See ``Rig.unmount`` there for why it matters.
            """
            ctl.run("unmount our filesystem", "umount", str(self.mountpoint))
            self.detach_copies()
            ctl.wait_until("nothing holds our device open",
                           lambda: self.open_count() == "0", 20)

        def detach_copies(self) -> None:
            """Remove our empty mountpoint directory and make it again.

            The kernel then detaches whatever other mount namespaces have mounted
            on it. ``rmdir`` refuses a directory that is not empty or that is
            still a mountpoint here. A process with a file open on a copy keeps the
            device open, and the caller's check then fails.
            """
            deadline = time.monotonic() + self.patience
            while (still_open := self.is_open()) and time.monotonic() < deadline:
                time.sleep(0.1)
            self.held_by = holders(ctl) if still_open else []
            if self.held_by:
                ctl.log("  still mounted elsewhere after our unmount: "
                        + ", ".join(self.held_by), terminal=False)
            ctl.log(f"            rmdir and mkdir {self.mountpoint}: detach copies",
                    terminal=False)
            self.mountpoint.rmdir()
            self.mountpoint.mkdir()

        def is_open(self) -> bool:
            """The open count for the log and the reader; also after an interrupt."""
            return ctl.run("is anything still using our device? (read-only)", "dmsetup",
                           "info", "-c", "--noheadings", "-o", "open", ctl.DM_NAME,
                           critical=True, check=False).stdout.strip() != "0"

        def remove(self) -> list[str]:
            """The pinned removal, with copies detached before it needs the device.

            Nothing here reports success. The pinned removal repeats every step
            that is still needed and says what is left behind.
            """
            self.held_by = []
            try:
                if self.work is not None and self.dm_created and self.unmounted():
                    self.detach_copies()
            except (ctl.ControlError, OSError) as error:
                ctl.log(f"  copies not detached: {error}", terminal=False)
            return super().remove()

        def unmounted(self) -> bool:
            """Take the filesystem down as the pinned removal does. True if it is."""
            if ctl.mounted_device(self.mountpoint) is None:
                return self.mountpoint.is_dir()
            ctl.run("remove our Redis container", "docker", "rm", "-f", ctl.CONTAINER,
                    critical=True, check=False)
            # umount would hang on a paused device, so a failure here ends it.
            ctl.run("make sure our device is not paused", "dmsetup", "resume",
                    ctl.DM_NAME, critical=True)
            for _ in range(10):  # the container may still be letting go
                if ctl.run("unmount our filesystem", "umount", str(self.mountpoint),
                           critical=True, check=False).returncode == 0:
                    break
                time.sleep(1)
            return ctl.mounted_device(self.mountpoint) is None

    return Rig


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
        return {"block": block, "restored": restored, "held_by": self.rig.held_by}

    def remove(self) -> dict:
        if self.rig is None:
            return {"left": [], "held_by": []}
        left, held_by = self.rig.remove(), self.rig.held_by
        if not left:
            self.rig = None
        return {"left": left, "held_by": held_by}


def copy_mounts(ctl: types.ModuleType) -> subprocess.Popen:
    """Start a process with its own copy of every mount, as a service has.

    This is what systemd does for a unit with ``PrivateMounts=yes``: a new mount
    namespace whose mounts are slaves of ours.
    """
    process = subprocess.Popen(
        ["unshare", "--mount", "--propagation", "slave", "sleep", "600"],
        env=ctl.CHILD_ENV, cwd="/", start_new_session=True,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ours = os.readlink("/proc/self/ns/mnt")

    def has_its_own_copy() -> bool:
        return (os.readlink(f"/proc/{process.pid}/ns/mnt") != ours
                and any(f"({process.pid})" in name for name in holders(ctl)))

    try:
        ctl.wait_until("another mount namespace has a copy of our mount",
                       has_its_own_copy, 10)
    except BaseException:
        process.kill()
        process.wait()
        raise
    return process


class StressServer(DeviceServer):
    """The same device, with a copy of its mount held during every unmount.

    A copy is made after each mount and lives until the device has been removed, so
    both the unmount in ``cycle`` and the one in ``remove`` meet one.
    """

    def __init__(self, *arguments) -> None:
        super().__init__(*arguments)
        self.copies: list[subprocess.Popen] = []
        self.patience = 5.0  # for the first device only

    def build(self) -> dict:
        reply = super().build()
        self.rig.patience, self.patience = self.patience, 0.0
        self.copies.append(copy_mounts(self.ctl))
        return reply

    def cycle(self) -> dict:
        reply = super().cycle()
        self.rig.patience = 0.0
        self.copies.append(copy_mounts(self.ctl))
        return reply

    def remove(self) -> dict:
        try:
            return super().remove()
        finally:
            while self.copies:
                process = self.copies.pop()
                process.kill()
                process.wait()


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

    server = (StressServer if sys.argv[1] == "stress" else DeviceServer)(
        ctl, user.pw_uid, user.pw_gid)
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
