r"""Does the dm-flakey fault destroy an unfsynced Redis record on this machine?

Two controls, and nothing else. No harness, no arm, no measurement:

* NEGATIVE -- write a record, kill Redis, unmount, remount, restart, with the
  device passing every write. The record must SURVIVE. If it does not, the
  procedure itself loses records and the positive control means nothing.
* POSITIVE -- the same steps, with the device failing every write from just
  before the record is written. ``WAITAOF`` must report failure and the record
  must be GONE. A baseline key made durable before the fault must still be there,
  so that "gone" cannot mean "the whole dataset was lost".

    sudo /usr/bin/python3 -I -B scripts/control_record_loss.py

**The fault is proved by behaviour.** ``dmsetup table`` names ``error_writes``
even for a device that passes every write, so the listing is logged and never
consulted. Instead the last 4 KiB of the device lie outside the filesystem, and
the script writes there directly (``O_DIRECT``). Armed means that write returns
EIO and the old bytes are still there afterwards. Because the block is outside
the filesystem, the probe cannot disturb the filesystem Redis is using.

**What it touches.** A 128 MiB file it creates under ``/var/tmp``, the loop
device and the device-mapper device over that file, one mount inside the same
directory, one container of its own, and one log file under ``.scratch/``. It
never takes a device name from the user, and it re-checks that the device leads
back to its own file before every format and mount. No package is installed and
nothing is downloaded.

**What it cannot do.** ``kill -9`` or a VM restart skips the cleanup. The next run
then refuses to start and prints the commands that remove the leftovers.

Exit status: 0 PASS, 1 FAIL, 2 refused before creating anything.
"""

from __future__ import annotations

import errno
import mmap
import os
import re
import secrets
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CONF = REPO / "redis" / "phase2.conf"
LOG_DIR = REPO / ".scratch" / "phase-96"

WORK_PARENT = Path("/var/tmp")
WORK_PREFIX = "aep-p96-"
DM_NAME = "aep-p96-flakey"
DM_PATH = f"/dev/mapper/{DM_NAME}"
CONTAINER = "aep-p96-redis"
#: The image compose.phase2.yml pins. Used only if already present.
IMAGE = ("redis:7.2.5-alpine@sha256:"
         "6aaf3f5e6bc8a592fbfe2cccf19eb36d27c39d12dab4f4b01556b7449e7b1f44")

DEVICE_BYTES = 128 * 1024 * 1024
#: Left outside the filesystem, at the end of the device, for the probe.
RESERVED_BYTES = 1024 * 1024
PROBE_OFFSET = DEVICE_BYTES - 4096

BASELINE_KEY = "aep:p96:baseline"
RECORD_KEY = "aep:p96:record"
WAITAOF_MS = 3000

#: Children get this and nothing else, so no DOCKER_* or DM_* variable applies.
CHILD_ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}

TOOLS = ("modprobe", "dmsetup", "losetup", "mkfs.ext4", "mount", "umount",
         "sync", "docker")


class Refused(Exception):
    """Something is not as expected. Nothing has been created."""


class ControlError(Exception):
    """A step failed. Cleanup runs and the result is FAIL."""


# ------------------------------------------------------------------- logging

_log_file = None
_interrupted: str | None = None
_started = time.monotonic()


def log(text: str, *, terminal: bool = True) -> None:
    if _log_file is not None:
        try:
            _log_file.write(text + "\n")
            _log_file.flush()
        except OSError as error:  # a full disk must not stop the cleanup
            terminal, text = True, f"{text}\n(NOT LOGGED: {error})"
    if terminal:
        try:
            print(text, flush=True)
        except OSError:  # a closed terminal must not stop the cleanup
            pass


def open_log() -> Path:
    """Create the log, owned by whoever owns .scratch rather than by root."""
    global _log_file
    scratch = LOG_DIR.parent
    if scratch.is_symlink() or not scratch.is_dir():
        raise Refused(f"{scratch} is not an ordinary directory")
    owner = scratch.stat()
    if LOG_DIR.is_symlink():
        raise Refused(f"{LOG_DIR} is a symbolic link")
    if not LOG_DIR.is_dir():
        LOG_DIR.mkdir()
        os.chown(LOG_DIR, owner.st_uid, owner.st_gid)
    path = LOG_DIR / time.strftime("control-%Y%m%dT%H%M%SZ.log", time.gmtime())
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    os.fchown(fd, owner.st_uid, owner.st_gid)
    _log_file = os.fdopen(fd, "w", encoding="utf-8")
    return path


# ------------------------------------------------------------ running commands

def on_signal(number: int, _frame: object) -> None:
    """Only note the signal. run() acts on it, between commands, never inside."""
    global _interrupted
    _interrupted = signal.Signals(number).name


def check_interrupt() -> None:
    if _interrupted:
        raise ControlError(f"interrupted by {_interrupted}")


def run(why: str, *argv: str, stdin: str | None = None, timeout: float = 60,
        check: bool = True, critical: bool = False) -> subprocess.CompletedProcess:
    """Run one command and log it with its reason, exit status and output.

    ``critical`` commands run even after a signal: they are the ones that undo.
    """
    if not critical:
        check_interrupt()
    log(f"[{time.monotonic() - _started:7.2f}s] $ {shlex.join(argv)}\n"
        f"            why: {why}", terminal=False)
    try:
        done = subprocess.run(
            argv, input="" if stdin is None else stdin, capture_output=True,
            text=True, timeout=timeout, env=CHILD_ENV, cwd="/",
            start_new_session=True,  # Ctrl-C reaches this script, not the child
        )
    except (subprocess.TimeoutExpired, OSError) as error:
        log(f"            did not complete: {error}", terminal=False)
        raise ControlError(f"{argv[0]} did not complete: {error}") from error
    output = (done.stdout + done.stderr).strip()
    log(f"            exit {done.returncode}"
        + "".join(f"\n            | {line}" for line in output.splitlines()),
        terminal=False)
    if check and done.returncode != 0:
        raise ControlError(f"`{shlex.join(argv)}` exited {done.returncode}: "
                           f"{output[-300:]}")
    return done


def wait_until(what: str, condition, seconds: float) -> None:
    deadline = time.monotonic() + seconds
    while not condition():
        if time.monotonic() > deadline:
            raise ControlError(f"timed out after {seconds:.0f}s waiting until {what}")
        time.sleep(0.1)


# --------------------------------------------------- facts read from the kernel

def device_number(path: str) -> str | None:
    """``major:minor`` of a block device node, or None if it is not one."""
    try:
        info = os.stat(path)
    except OSError:
        return None
    if not stat.S_ISBLK(info.st_mode):
        return None
    return f"{os.major(info.st_rdev)}:{os.minor(info.st_rdev)}"


def loop_backing_file(loop: str) -> str | None:
    try:
        return (Path("/sys/block") / Path(loop).name / "loop" / "backing_file"
                ).read_text(encoding="utf-8").rstrip("\n")
    except OSError:
        return None


def mounted_device(mountpoint: Path) -> str | None:
    """``major:minor`` of what is mounted exactly at `mountpoint`, if anything."""
    found = None
    for line in Path("/proc/self/mountinfo").read_text(encoding="utf-8").splitlines():
        fields = line.split()
        if fields[4] == str(mountpoint):
            found = fields[2]
    return found


def probe_write(marker: str) -> str:
    """Write one block outside the filesystem, bypassing every cache.

    Returns "written", or the name of the error, such as "EIO".
    """
    block = mmap.mmap(-1, 4096)  # page-aligned, as O_DIRECT requires
    block.write(marker.encode() * 4096)
    try:
        fd = os.open(DM_PATH, os.O_WRONLY | os.O_DIRECT)
        try:
            count = os.pwrite(fd, block, PROBE_OFFSET)
        finally:
            os.close(fd)
    except OSError as error:
        return errno.errorcode.get(error.errno, str(error.errno))
    return "written" if count == 4096 else f"short write of {count} bytes"


def probe_read() -> str:
    """The marker now in that block, read from the device rather than a cache."""
    block = mmap.mmap(-1, 4096)
    try:
        fd = os.open(DM_PATH, os.O_RDONLY | os.O_DIRECT)
        try:
            os.preadv(fd, [block], PROBE_OFFSET)
        finally:
            os.close(fd)
    except OSError as error:
        return errno.errorcode.get(error.errno, str(error.errno))
    content = set(block[:])
    return chr(content.pop()) if len(content) == 1 else "mixed content"


# ------------------------------------------------------------------- preflight

def preflight() -> None:
    """Every reason not to start. Read-only: nothing is created or changed."""
    if sys.platform != "linux":
        raise Refused("this is not Linux")
    missing = [t for t in TOOLS if shutil.which(t, path=CHILD_ENV["PATH"]) is None]
    if missing:
        raise Refused(f"missing tools: {', '.join(missing)}")
    if not CONF.is_file():
        raise Refused(f"{CONF} is missing")
    panic = Path("/proc/sys/kernel/panic_on_warn")
    if panic.exists() and panic.read_text().strip() != "0":
        raise Refused("kernel.panic_on_warn is set: a warning caused by the "
                      "injected I/O errors would restart this machine")
    if shutil.disk_usage(WORK_PARENT).free < 8 * DEVICE_BYTES:
        raise Refused(f"less than 1 GiB is free under {WORK_PARENT}")

    leftovers = [str(p) for p in WORK_PARENT.glob(WORK_PREFIX + "*")]
    if os.path.lexists(DM_PATH):
        leftovers.append(DM_PATH)
    if run("is a container with our name already there? (read-only)",
           "docker", "ps", "-aq", "--filter", f"name=^/{CONTAINER}$").stdout.strip():
        leftovers.append(f"container {CONTAINER}")
    if leftovers:
        raise Refused(
            "leftovers of an earlier run exist: " + ", ".join(leftovers)
            + "\nCheck that no other run is active, then remove them with:\n"
            f"  sudo docker rm -f {CONTAINER}\n"
            f"  sudo dmsetup resume {DM_NAME}     (a paused device would hang umount)\n"
            f"  sudo umount {WORK_PARENT}/{WORK_PREFIX}*/mnt\n"
            f"  sudo dmsetup remove {DM_NAME}\n"
            f"  losetup -a | grep {WORK_PREFIX}     (then: sudo losetup -d <that device>)\n"
            f"  sudo rm -r --one-file-system {WORK_PARENT}/{WORK_PREFIX}*")
    if run("is the pinned Redis image already here? (read-only, never pulled)",
           "docker", "image", "inspect", "-f", "{{.Id}}", IMAGE,
           check=False).returncode != 0:
        raise Refused(f"the pinned image is not present: {IMAGE}")


# ------------------------------------------------------------------- the device

class Rig:
    """One loop-backed file with everything stacked on it, and its removal."""

    def __init__(self) -> None:
        self.work: Path | None = None
        self.loop: str | None = None
        self.sectors = 0
        self.dm_created = False
        self.container = False
        self.loaded_module = False

    @property
    def backing(self) -> Path:
        assert self.work is not None
        return self.work / "backing.img"

    @property
    def mountpoint(self) -> Path:
        assert self.work is not None
        return self.work / "mnt"

    # -- building

    def build(self) -> None:
        if not Path("/sys/module/dm_flakey").exists():
            self.loaded_module = True
            run("load the kernel's fault-injection target; unloaded at the end",
                "modprobe", "dm-flakey")

        self.work = Path(tempfile.mkdtemp(prefix=WORK_PREFIX, dir=WORK_PARENT))
        self.mountpoint.mkdir()
        with open(self.backing, "xb") as handle:
            os.posix_fallocate(handle.fileno(), 0, DEVICE_BYTES)

        self.loop = run(
            "present our own file as a block device; the kernel picks a free loop number",
            "losetup", "--find", "--show", "--nooverlap", str(self.backing),
        ).stdout.strip()
        self.assert_loop_is_ours()
        self.sectors = DEVICE_BYTES // 512

        self.dm_created = True
        run("put a dm-flakey device over that loop device, passing all I/O",
            "dmsetup", "create", DM_NAME, "--table", self.table(armed=False))
        wait_until(f"{DM_PATH} exists", lambda: device_number(DM_PATH), 10)
        self.assert_device_is_ours()
        blocks = (DEVICE_BYTES - RESERVED_BYTES) // 4096
        run("format our device, leaving its last 1 MiB outside the filesystem",
            "mkfs.ext4", "-q", "-F", "-b", "4096", "-E",
            "nodiscard,lazy_itable_init=0,lazy_journal_init=0",
            DM_PATH, str(blocks))
        self.mount()
        (self.mountpoint / "redis").mkdir()

    def assert_loop_is_ours(self) -> None:
        loop = self.loop or ""
        number = device_number(loop) or ""
        if not re.fullmatch(r"/dev/loop\d+", loop) or not number.startswith("7:"):
            raise ControlError(f"{loop!r} is not a loop device")
        if loop_backing_file(loop) != str(self.backing):
            raise ControlError(f"{loop} is not backed by {self.backing}")

    def assert_device_is_ours(self) -> None:
        """The dm device rests on our loop device only, and that on our file."""
        self.assert_loop_is_ours()
        assert self.loop is not None
        listed = run("which devices does ours rest on? (read-only)",
                     "dmsetup", "deps", "-o", "devno", DM_NAME).stdout
        under = [f"{a}:{b}" for a, b in re.findall(r"\((\d+),\s*(\d+)\)", listed)]
        if under != [device_number(self.loop)]:
            raise ControlError(f"{DM_NAME} rests on {under}, not only on {self.loop}")
        own = run("what is our device's number? (read-only)", "dmsetup", "info", "-c",
                  "--noheadings", "--separator", ":", "-o", "major,minor",
                  DM_NAME).stdout.strip()
        if own != device_number(DM_PATH):
            raise ControlError(f"{DM_PATH} is {device_number(DM_PATH)}, not {own}")

    # -- the fault

    def table(self, *, armed: bool) -> str:
        """``0 1`` is always down, ``1 0`` always up: seconds up, seconds down."""
        mode = "0 1 1 error_writes" if armed else "1 0"
        return f"0 {self.sectors} flakey {self.loop} 0 {mode}"

    def switch(self, *, armed: bool) -> None:
        """Swap the table on the live device.

        The new table is loaded first, so the device is suspended only for the
        swap. ``--nolockfs --noflush`` keep the swap from writing out cached data,
        which would save the very record the fault has to destroy.
        """
        what = "FAIL every write" if armed else "pass all I/O"
        run(f"stage a table that makes our device {what}; not active yet",
            "dmsetup", "reload", DM_NAME, "--table", self.table(armed=armed))
        try:
            run("pause our device for the swap, without flushing cached data",
                "dmsetup", "suspend", "--nolockfs", "--noflush", DM_NAME)
        finally:
            run("resume our device, which activates the staged table",
                "dmsetup", "resume", DM_NAME, critical=True)
        run("log the listing for the reader; NOT used as evidence (read-only)",
            "dmsetup", "table", DM_NAME)

    # -- mounting

    def mount(self) -> None:
        self.assert_device_is_ours()
        run("mount our device inside our own directory",
            "mount", "-t", "ext4", "-o", "nodev,nosuid,errors=remount-ro",
            DM_PATH, str(self.mountpoint))
        if mounted_device(self.mountpoint) != device_number(DM_PATH):
            raise ControlError("the mount does not lead to our device")

    def unmount(self) -> None:
        """Unmount, then require that nobody holds the device.

        An open count of 0 is what makes this discard the page cache: the kernel
        drops a device's cached pages with its last user. Until then a remount
        could be served from memory. It replaces a system-wide drop_caches.
        """
        run("unmount our filesystem", "umount", str(self.mountpoint))
        wait_until("nothing holds our device open", lambda: self.open_count() == "0", 20)

    def open_count(self) -> str:
        return run("is anything still using our device? (read-only)", "dmsetup",
                   "info", "-c", "--noheadings", "-o", "open", DM_NAME).stdout.strip()

    # -- Redis

    def create_redis(self) -> None:
        self.container = True
        run("create our own Redis container: no network, data on our device",
            "docker", "create", "--pull", "never", "--name", CONTAINER,
            "--network", "none", "--restart", "no",
            "--mount", f"type=bind,src={self.mountpoint}/redis,dst=/data",
            "--mount", f"type=bind,src={CONF},"
                       "dst=/usr/local/etc/redis/redis.conf,readonly",
            IMAGE, "redis-server", "/usr/local/etc/redis/redis.conf")

    def start_redis(self) -> None:
        run("start our Redis container", "docker", "start", CONTAINER)
        wait_until("Redis answers PING", lambda: self.cli("PING", check=False) == ["PONG"], 30)
        inside = run("does /data in the container lead to our device? (read-only)",
                     "docker", "exec", CONTAINER, "stat", "-c", "%d", "/data"
                     ).stdout.strip()
        if inside != str(os.stat(self.mountpoint).st_dev):
            raise ControlError("Redis is not writing to our device")

    def cli(self, *commands: str, check: bool = True) -> list[str]:
        """Send commands down ONE connection: WAITAOF covers only its own writes."""
        return run("talk to our Redis", "docker", "exec", "-i", CONTAINER, "redis-cli",
                   stdin="\n".join(commands) + "\n", check=check).stdout.splitlines()

    def inspect(self, template: str) -> str:
        return run("read our container's state (read-only)", "docker", "inspect",
                   "-f", template, CONTAINER).stdout.strip()

    def on_disk(self, token: str) -> bool:
        """Is `token` in any AOF file on the freshly mounted filesystem?"""
        files = sorted((self.mountpoint / "redis" / "appendonlydir").iterdir())
        if not files:
            raise ControlError("there are no AOF files after the remount")
        return any(token.encode() in f.read_bytes() for f in files)

    # -- removal

    def remove(self) -> list[str]:
        """Undo build() in reverse. Every step runs; returns what is left behind."""
        left: list[str] = []

        def attempt(label: str, why: str, *argv: str, tries: int = 1) -> bool:
            for number in range(tries):
                try:
                    if run(why, *argv, critical=True, check=False).returncode == 0:
                        return True
                except ControlError:
                    pass
                if number + 1 < tries:
                    time.sleep(1)
            left.append(label)
            return False

        if self.container:
            attempt(f"container {CONTAINER}", "remove our Redis container",
                    "docker", "rm", "-f", CONTAINER, tries=3)
        running = True
        if self.dm_created and os.path.lexists(DM_PATH):
            # Harmless if it is already running.
            running = attempt(f"{DM_NAME} may be suspended",
                              "make sure our device is not paused",
                              "dmsetup", "resume", DM_NAME, tries=3)
        if self.work is not None and mounted_device(self.mountpoint) and not running:
            left.append(f"mount {self.mountpoint} (umount would hang while paused)")
        elif self.work is not None and mounted_device(self.mountpoint):
            attempt(f"mount {self.mountpoint}", "unmount our filesystem",
                    "umount", str(self.mountpoint), tries=10)
        if self.dm_created and os.path.lexists(DM_PATH):
            attempt(f"device {DM_PATH}", "remove our dm-flakey device",
                    "dmsetup", "remove", "--retry", DM_NAME, tries=3)
        if self.work is not None:
            # Found by our file rather than by name, so this also covers a failure
            # between attaching the loop device and recording which one it was.
            for entry in Path("/sys/block").glob("loop*"):
                loop = f"/dev/{entry.name}"
                if loop_backing_file(loop) != str(self.backing):
                    continue
                attempt(f"loop device {loop}", "detach our file from its loop device",
                        "losetup", "-d", loop, tries=3)
                for _ in range(50):
                    if loop_backing_file(loop) != str(self.backing):
                        break
                    time.sleep(0.1)
                else:
                    left.append(f"loop device {loop} still attached")
            if not left:
                try:  # exact names and empty directories only, never a tree
                    self.backing.unlink(missing_ok=True)
                    if self.mountpoint.exists():
                        self.mountpoint.rmdir()
                    self.work.rmdir()
                except OSError as error:
                    left.append(f"{self.work} ({error})")
            else:
                left.append(f"directory {self.work}")
        if self.loaded_module and Path("/sys/module/dm_flakey").exists():
            attempt("kernel module dm_flakey", "unload the module this script loaded",
                    "modprobe", "-r", "dm-flakey", tries=3)
        return left


# ----------------------------------------------------------------- the controls

def control(rig: Rig, *, armed: bool) -> bool:
    """One control. The only difference between the two is `armed`."""
    results: list[bool] = []

    def expect(claim: str, observed: object, wanted: object) -> None:
        good = observed == wanted
        results.append(good)
        log(f"  [{'ok' if good else 'NOT OK'}] {claim}: {observed}"
            + ("" if good else f"   (expected {wanted})"))

    probe_wanted = "EIO" if armed else "written"
    baseline = "baseline-" + secrets.token_hex(12)
    record = "record-" + secrets.token_hex(12)

    rig.build()
    rig.create_redis()
    rig.start_redis()
    settings = rig.cli("CONFIG GET appendonly", "CONFIG GET appendfsync", "CONFIG GET dir")
    expect("Redis settings", " ".join(settings),
           "appendonly yes appendfsync everysec dir /data")

    # Before the fault: one durable key, and a device that accepts writes.
    expect("baseline key: SET, WAITAOF [local, replicas]",
           rig.cli(f"SET {BASELINE_KEY} {baseline}", f"WAITAOF 1 0 {WAITAOF_MS}"),
           ["OK", "1", "0"])
    run("settle our filesystem only, so nothing older is pending",
        "sync", "-f", str(rig.mountpoint))
    expect("direct write to the device before the switch", probe_write("A"), "written")

    # The fault, or the identical switch without it.
    rig.switch(armed=armed)
    expect("direct write to the device after the switch", probe_write("B"), probe_wanted)

    # The record.
    expect("record: SET, WAITAOF [local, replicas]",
           rig.cli(f"SET {RECORD_KEY} {record}", f"WAITAOF 1 0 {WAITAOF_MS}"),
           ["OK", "0" if armed else "1", "0"])
    expect("Redis holds the record in memory before the kill",
           rig.cli(f"GET {RECORD_KEY}"), [record])
    expect("direct write to the device just before the kill", probe_write("C"), probe_wanted)

    # Kill, unmount, remount, restart.
    first_start = rig.inspect("{{.State.StartedAt}}")
    run("kill our Redis with SIGKILL", "docker", "kill", "-s", "KILL", CONTAINER)
    wait_until("Redis has stopped",
               lambda: rig.inspect("{{.State.Running}}") == "false", 20)
    expect("Redis exit status (137 = SIGKILL)", rig.inspect("{{.State.ExitCode}}"), "137")
    run("log what Redis said about its AOF (read-only)", "docker", "logs", CONTAINER)
    rig.unmount()
    rig.switch(armed=False)
    expect("block outside the filesystem now holds (A = later writes never landed)",
           probe_read(), "A" if armed else "C")
    expect("direct write to the device after the restore", probe_write("D"), "written")
    rig.mount()
    expect("baseline key is in the AOF on the device", rig.on_disk(baseline), True)
    expect("record is in the AOF on the device", rig.on_disk(record), not armed)
    rig.start_redis()
    expect("Redis was restarted", rig.inspect("{{.State.StartedAt}}") != first_start, True)
    expect("baseline key after the restart", rig.cli(f"GET {BASELINE_KEY}"), [baseline])
    # redis-cli prints an empty line for a key that does not exist.
    expect("record after the restart (empty = gone)",
           rig.cli(f"GET {RECORD_KEY}"), [""] if armed else [record])
    expect("record EXISTS after the restart",
           rig.cli(f"EXISTS {RECORD_KEY}"), ["0" if armed else "1"])
    return all(results)


def run_control(name: str, *, armed: bool) -> bool:
    """Build, run, and always remove. A leftover also counts as a failure."""
    log(f"\n{name} CONTROL ({'fault armed' if armed else 'same steps, no fault'})")
    rig = Rig()
    passed = False
    try:
        passed = control(rig, armed=armed)
    except Exception as error:  # noqa: BLE001 -- any failure is a FAIL, then cleanup
        log(f"  [NOT OK] stopped: {type(error).__name__}: {error}")
    finally:
        left = rig.remove()
    log("  cleanup: " + ("complete" if not left else "INCOMPLETE, left behind: "
                         + "; ".join(left)))
    log(f"  {name} CONTROL: {'PASS' if passed else 'FAIL'}")
    return passed and not left


def main() -> int:
    if len(sys.argv) > 1:
        print("This script takes no arguments; read its first lines for what it does.")
        return 2
    if os.geteuid() != 0:
        print("REFUSED: root is needed. Nothing was created.\n"
              f"Run: sudo /usr/bin/python3 -I -B {Path(__file__).resolve()}")
        return 2
    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT):
        signal.signal(number, on_signal)

    path = None
    try:
        path = open_log()
        log(f"dm-flakey record-loss controls, {time.strftime('%Y-%m-%d %H:%M:%SZ', time.gmtime())}")
        log(f"kernel {os.uname().release}; image {IMAGE}")
        preflight()
    except (Refused, ControlError, OSError) as error:
        log(f"\nREFUSED: {error}\nNothing was created except the log.\n"
            "RESULT: FAIL (not run)")
        return 2

    # Negative first: if the procedure alone loses the record, stop there.
    passed = run_control("NEGATIVE", armed=False)
    if passed:
        passed = run_control("POSITIVE", armed=True)
    else:
        log("\nPOSITIVE CONTROL: not run, because the negative control failed or "
            "left something behind")

    log("")
    if passed:
        log("RESULT: PASS. On this machine the fault destroys an unfsynced Redis record "
            "and WAITAOF reports the failure; without the fault the same steps keep it.")
    else:
        log("RESULT: FAIL. The controls do not establish that the fault works here. "
            "See the lines marked NOT OK, or INCOMPLETE.")
    log(f"log: {path}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
