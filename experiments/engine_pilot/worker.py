"""One workflow, two steps, in one engine. Runs in the pilot's own environment.

    charge  -> one non-idempotent POST to the mock API
    notify  -> does nothing

The program holds at named points, says so on stdout, and goes on when a line
arrives on stdin. The harness injects the fault while it holds. Started with
``--recover`` it never holds: it lets the engine finish what it finds.

    ready        in ``charge``, before the POST
    effect_done  in ``charge``, after the POST was answered, before the step returns
    next_step    in ``notify``, once ``charge`` is seen as recorded by a second
                 connection to the engine's own database

Each engine is used as its documentation shows. No idempotency key is sent, and
there is no retry in this file.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
import urllib.request

ENDPOINT = "ledger_postings"  # the mock endpoint that offers no read-back
APP = "engine-pilot"
SEEN_TIMEOUT = 10.0

_out = os.fdopen(os.dup(1), "w", buffering=1)
os.dup2(2, 1)  # whatever an engine prints must not reach the harness's channel


def say(point: str, **facts) -> None:
    _out.write(json.dumps({"point": point, **facts}) + "\n")
    _out.flush()


def hold(point: str, **facts) -> None:
    if ARGS.recover:
        return
    say(point, **facts)
    if not sys.stdin.readline():
        os._exit(3)  # the harness is gone


def post_effect(execution: str) -> str:
    envelope = {
        "connector_operation": "charge", "operation_version": "1", "target": execution,
        "public_fields": [{"name": "action", "value": "charge"},
                          {"name": "amount_minor", "value": 100}]}
    request = urllib.request.Request(
        f"{ARGS.api}/v1/endpoints/{ENDPOINT}/mutations",
        data=json.dumps(envelope).encode(), headers={"content-type": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as reply:
        return json.load(reply)["call_id"]


def wait_until_seen(is_recorded) -> bool:
    deadline = time.monotonic() + SEEN_TIMEOUT
    while time.monotonic() < deadline:
        if is_recorded():
            return True
        time.sleep(0.001)
    return False


# ------------------------------------------------------------------------ DBOS


def run_dbos() -> None:
    from dbos import DBOS, SetWorkflowID

    config = {"name": APP}
    if ARGS.url:  # without it DBOS picks its own default, SQLite in the current directory
        config["system_database_url"] = ARGS.url
    DBOS(config=config)
    second: dict = {}

    def settings() -> dict:
        import sqlalchemy as sa
        from dbos._dbos import _get_dbos_instance
        engine = _get_dbos_instance()._sys_db.engine  # DBOS's own, so its own settings
        names = (("synchronous_commit", "fsync", "full_page_writes", "wal_writer_delay")
                 if ARGS.url else ("journal_mode", "synchronous"))
        verb = "SHOW" if ARGS.url else "PRAGMA"
        with engine.connect() as connection:
            return {n: str(connection.execute(sa.text(f"{verb} {n}")).scalar())
                    for n in names}

    def open_second() -> None:
        if ARGS.url:
            import psycopg
            second["db"] = psycopg.connect(
                ARGS.url.replace("postgresql+psycopg://", "postgresql://"), autocommit=True)
            second["sql"] = ("SELECT count(*) FROM dbos.operation_outputs "
                             "WHERE workflow_uuid = %s AND function_name LIKE %s")
        else:
            second["db"] = sqlite3.connect("file:engine_pilot.sqlite?mode=ro", uri=True,
                                           check_same_thread=False)
            second["sql"] = ("SELECT count(*) FROM operation_outputs "
                             "WHERE workflow_uuid = ? AND function_name LIKE ?")
        is_recorded()

    def is_recorded() -> bool:
        row = second["db"].execute(second["sql"], (ARGS.execution, "%charge")).fetchone()
        return row[0] > 0

    @DBOS.step()
    def charge(execution: str) -> str:
        if not ARGS.recover:
            open_second()
            hold("ready", settings=settings())
        call = post_effect(execution)
        hold("effect_done")
        return call

    @DBOS.step()
    def notify(execution: str) -> str:
        if not ARGS.recover:
            hold("next_step", seen=wait_until_seen(is_recorded))
        return "ok"

    @DBOS.workflow()
    def order(execution: str) -> str:
        call = charge(execution)
        notify(execution)
        return call

    DBOS.launch()  # DBOS recovers its own pending workflows here
    if ARGS.recover:
        status = DBOS.get_workflow_status(ARGS.execution)
        if status is None:
            say("finished", outcome="workflow unknown to the engine")
            return
        DBOS.retrieve_workflow(ARGS.execution).get_result()
        say("finished", outcome="completed")
    else:
        with SetWorkflowID(ARGS.execution):
            order(ARGS.execution)
        say("finished", outcome="completed without a fault")


# ------------------------------------------------------------------- LangGraph


def run_langgraph() -> None:
    from typing import TypedDict

    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.graph import END, START, StateGraph

    class State(TypedDict, total=False):
        execution: str
        call: str

    second: dict = {}

    def is_recorded() -> bool:
        """Is there a checkpoint written after ``charge`` ended?"""
        rows = second["db"].execute(
            "SELECT metadata FROM checkpoints WHERE thread_id = ?", (ARGS.execution,))
        return any(json.loads(bytes(m) if not isinstance(m, str) else m)["step"] >= 1
                   for (m,) in rows)

    def charge(state: State) -> State:
        if not ARGS.recover:
            second["db"] = sqlite3.connect("file:checkpoints.sqlite?mode=ro", uri=True,
                                           check_same_thread=False)
            hold("ready", settings={
                "journal_mode": pragma("journal_mode"), "synchronous": pragma("synchronous"),
                "durability": ARGS.durability or "not given (async)"})
        call = post_effect(state["execution"])
        hold("effect_done")
        return {"call": call}

    def notify(state: State) -> State:
        if not ARGS.recover:
            hold("next_step", seen=wait_until_seen(is_recorded))
        return {}

    def pragma(name: str) -> str:
        with saver.lock:
            return str(connection.execute(f"PRAGMA {name}").fetchone()[0])

    graph = StateGraph(State)
    graph.add_node("charge", charge)
    graph.add_node("notify", notify)
    graph.add_edge(START, "charge")
    graph.add_edge("charge", "notify")
    graph.add_edge("notify", END)

    connection = sqlite3.connect("checkpoints.sqlite", check_same_thread=False)
    if ARGS.synchronous:
        connection.execute(f"PRAGMA synchronous={ARGS.synchronous}")
    saver = SqliteSaver(connection)
    app = graph.compile(checkpointer=saver)
    config = {"configurable": {"thread_id": ARGS.execution}}
    options = {"durability": ARGS.durability} if ARGS.durability else {}
    if ARGS.recover:
        # LangGraph has no recovery of its own: this call is its documented way.
        if saver.get_tuple(config) is None:
            say("finished", outcome="workflow unknown to the engine")
            return
        app.invoke(None, config, **options)
        say("finished", outcome="completed")
    else:
        app.invoke({"execution": ARGS.execution}, config, **options)
        say("finished", outcome="completed without a fault")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", choices=("dbos", "langgraph"))
    parser.add_argument("--execution", required=True)
    parser.add_argument("--api", required=True)
    parser.add_argument("--url", help="DBOS: PostgreSQL URL; none means DBOS's default")
    parser.add_argument("--durability", help="LangGraph: none means its default")
    parser.add_argument("--synchronous", help="LangGraph: none means SQLite's default")
    parser.add_argument("--recover", action="store_true")
    global ARGS
    ARGS = parser.parse_args()
    {"dbos": run_dbos, "langgraph": run_langgraph}[ARGS.engine]()
    _out.flush()
    os._exit(0)  # do not wait for an engine's background threads


if __name__ == "__main__":
    main()
