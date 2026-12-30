r"""The privileged half of the phase 111 pilot. Run by the author with sudo.

    sudo /usr/bin/python3 -I -B scripts/engine_pilot_device.py smoke
    sudo /usr/bin/python3 -I -B scripts/engine_pilot_device.py pilot

Every step that needs root is here. It is the device of the record-loss
collections with other names and one other switch. It loads
``record_loss_device.py``, which loads ``control_record_loss.py``. Both are checked
against a SHA-256 first, so root runs those exact bytes or nothing.

**What it touches, and nothing else**

* a 256 MiB file in a new directory ``/var/tmp/aep-p111-*``
* the free loop device the kernel picks for that file
* the device-mapper device ``aep-p111-flakey`` over that loop device
* one ext4 mount inside that same directory
* the container ``aep-p111-postgres``, which it only removes
* the kernel module ``dm_flakey``, unloaded at the end if this script loaded it
* a log in ``.scratch/phase-111``

All of it is made and removed again for every execution. If something is left, the
script says what, and the next start refuses and prints the commands that remove it.

The harness runs without root, as the user who called sudo. It can send six words
and no arguments:

    build    make the file, the devices, the filesystem and the mount
    cut      FAIL every write from now on, without flushing anything first
    sham     the same switch, with the device left passing every write
    probe    write one block outside the filesystem
    cycle    unmount, let writes pass, read that block, mount again
    remove   take everything down

``cut`` differs from ``arm`` of the earlier collections in one respect: ``arm`` first
runs ``sync``, which would save the very records this pilot asks about. The harness
settles the filesystem itself, before the external effect.

Exit status: the harness's own, 1 if anything was left behind, 2 if refused.
"""

from __future__ import annotations

import hashlib
import os
import signal
import socket
import subprocess
import sys
import types
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BASE = REPO / "scripts" / "record_loss_device.py"
BASE_SHA256 = "724b9c5e8f5d11a71d38aca03e43932742a92db928fb7f135b2ebf537be8e0b3"
SCRATCH = REPO / ".scratch" / "phase-111"
IMAGE = ("postgres@sha256:"
         "84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325")
MODES = ("smoke", "pilot")


def load() -> tuple[types.ModuleType, types.ModuleType]:
    """The two earlier scripts, unchanged, with this pilot's own names in them."""
    source = BASE.read_bytes()
    if hashlib.sha256(source).hexdigest() != BASE_SHA256:
        raise SystemExit(f"REFUSED: {BASE} is not the version this script was written for")
    base = types.ModuleType("record_loss_device")
    base.__file__ = str(BASE)
    exec(compile(source, str(BASE), "exec", dont_inherit=True), base.__dict__)
    ctl = base.load_control()  # checks the SHA-256 of the control script
    ctl.WORK_PREFIX = "aep-p111-"
    ctl.DM_NAME = "aep-p111-flakey"
    ctl.DM_PATH = f"/dev/mapper/{ctl.DM_NAME}"
    ctl.CONTAINER = "aep-p111-postgres"
    ctl.IMAGE = IMAGE
    ctl.LOG_DIR = SCRATCH
    ctl.DEVICE_BYTES = 256 * 1024 * 1024  # PostgreSQL does not fit well in 128 MiB
    ctl.PROBE_OFFSET = ctl.DEVICE_BYTES - 4096
    return base, ctl


def server_class(base: types.ModuleType) -> type:
    class PilotServer(base.DeviceServer):
        """build, probe, cycle and remove are the earlier ones."""

        def answer(self, word: str) -> dict:
            if word == "arm":
                return {"error": "unknown word"}
            if word != "cut":
                return super().answer(word)
            if self.rig is None:
                return {"error": "cut: wrong order"}
            try:
                return self.switch(True)
            except Exception as error:  # noqa: BLE001 -- the harness decides
                self.ctl.log(f"  cut failed: {type(error).__name__}: {error}")
                return {"error": f"cut: {type(error).__name__}: {error}"}

        def switch(self, armed: bool) -> dict:
            """No sync here. ``Rig.switch`` does not flush either."""
            before = self.ctl.probe_write("A")
            self.rig.switch(armed=armed)
            return {"before": before, "after": self.ctl.probe_write("B")}

    return PilotServer


def start_harness(mode: str, user, fd: int) -> subprocess.Popen:
    return subprocess.Popen(
        [str(REPO / ".venv" / "bin" / "python"), "-B", "-m",
         "experiments.engine_pilot.harness", mode, "--device-fd", str(fd)],
        cwd=REPO, pass_fds=[fd], user=user.pw_uid, group=user.pw_gid,
        extra_groups=os.getgrouplist(user.pw_name, user.pw_gid), umask=0o022,
        env={"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": user.pw_dir,
             "USER": user.pw_name, "LC_ALL": "C.UTF-8"})


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in MODES:
        print(f"usage: engine_pilot_device.py {'|'.join(MODES)}")
        return 2
    if os.geteuid() != 0:
        print("REFUSED: root is needed. Nothing was created.\n"
              f"Run: sudo /usr/bin/python3 -I -B {Path(__file__).resolve()} {sys.argv[1]}")
        return 2
    base, ctl = load()
    user = base.caller()
    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT):
        signal.signal(number, ctl.on_signal)
    try:
        log = ctl.open_log()
        ctl.preflight()
    except (ctl.Refused, ctl.ControlError, OSError) as error:
        ctl.log(f"REFUSED: {error}\nNothing was created except the log.")
        return 2

    server = server_class(base)(ctl, user.pw_uid, user.pw_gid)
    harness, status, unload = None, 1, False
    ours, theirs = socket.socketpair()
    try:
        if not Path("/sys/module/dm_flakey").exists():
            unload = True
            ctl.run("load the kernel's fault-injection target; unloaded at the end",
                    "modprobe", "dm-flakey")
        harness = start_harness(sys.argv[1], user, theirs.fileno())
        theirs.close()
        base.serve(server, ours, lambda: ctl._interrupted)
    except Exception as error:  # noqa: BLE001 -- cleanup must still run
        ctl.log(f"stopped: {type(error).__name__}: {error}")
    finally:
        ours.close()  # a harness still waiting for an answer gets an error, not a hang
        if harness is not None:
            try:
                status = harness.wait(timeout=120)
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
