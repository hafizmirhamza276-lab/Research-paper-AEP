r"""What Redis 7.2.5 does when the append-only file cannot be synced. No root needed.

    .venv/bin/python -m tests.redis_fsync_failure_probe

It starts its own Redis container twice on the same data. The second time a seccomp rule
makes ``fdatasync`` and ``fsync`` return EIO, and one record is written by a Lua script,
as the protocol writes its intent. Nothing here is a test of the protocol, and the fault
is not the one of the record-loss cell: there the disk itself refuses the write.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

import redis

from experiments.record_loss import CONF, IMAGE

NAME, PORT = "aep-p107-fsync-probe", 6398
SYNC_FAILS = {"defaultAction": "SCMP_ACT_ALLOW", "syscalls": [
    {"names": ["fdatasync", "fsync"], "action": "SCMP_ACT_ERRNO", "errnoRet": 5}]}


def docker(*argv: str, check: bool = True) -> str:
    done = subprocess.run(["docker", *argv], capture_output=True, text=True)
    if check and done.returncode:
        raise SystemExit(f"docker {argv[0]}: {done.stderr}")
    return (done.stdout + done.stderr).strip()


def start(top: Path, setting: str, *, broken: bool) -> redis.Redis:
    docker("rm", "-f", NAME, check=False)
    rule = ["--security-opt", f"seccomp={top / 'rule.json'}"] if broken else []
    docker("run", "-d", "--pull", "never", "--name", NAME, "--restart", "no", *rule,
           "--user", f"{os.getuid()}:{os.getgid()}", "-p", f"127.0.0.1:{PORT}:6379",
           "-v", f"{top / setting}:/data", "-v", f"{CONF}:/redis.conf:ro",
           IMAGE, "redis-server", "/redis.conf", "--appendfsync", setting)
    client = redis.Redis(port=PORT, socket_timeout=5)
    for _ in range(200):
        try:
            client.ping()
            return client
        except redis.RedisError:
            time.sleep(0.05)
    raise SystemExit(f"Redis did not start: {docker('logs', NAME, check=False)}")


def show(label: str, ask: Callable[[], Any]) -> None:
    try:
        answer = repr(ask())
    except redis.RedisError as error:
        answer = f"{type(error).__name__}: {error}"
    print(f"  {label:<22} {answer}")


def probe(top: Path, setting: str) -> None:
    print(f"appendfsync {setting}, every sync fails")
    (top / setting).mkdir()
    start(top, setting, broken=False).set("baseline", 1)
    docker("stop", NAME)
    client = start(top, setting, broken=True)

    def status() -> str:
        return client.info("persistence")["aof_last_write_status"]

    write = client.register_script("redis.call('SET', KEYS[1], ARGV[1]) return 'accepted'")
    show("status before", status)
    show("write the record", lambda: write(keys=["record"], args=["x"]))
    if setting == "everysec":
        show("WAITAOF 1 0 2000", lambda: client.execute_command("WAITAOF", 1, 0, 2000))
        show("status after", status)
        show("the next write", lambda: client.set("later", "x"))
    time.sleep(0.5)
    print("  container             ", docker("inspect", "-f", "running={{.State.Running}} "
                                             "exit={{.State.ExitCode}}", NAME))
    for line in docker("logs", NAME).splitlines():
        if "Exiting" in line or "fsync" in line:
            print("  log                   ", line)


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="fsync-probe-") as name:
        (Path(name) / "rule.json").write_text(json.dumps(SYNC_FAILS))
        try:
            for setting in ("always", "everysec"):
                probe(Path(name), setting)
        finally:
            docker("rm", "-f", NAME, check=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
