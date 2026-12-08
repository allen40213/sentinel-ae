import sqlite3

from sentinel_ae.journal import ActionJournal


def test_reconcile_after_crash_marks_unknown_and_blocks_retry(tmp_path):
    p = tmp_path / "j.sqlite"
    j = ActionJournal(p)
    j.record_intent("t1", "task", "submit", "effect-1", idempotent=False)
    j.set_status("t1", "dispatched")
    j.record_intent("t2", "task", "set", "effect-2", idempotent=True)  # never dispatched
    j.close()  # crash: no outcome recorded

    j2 = ActionJournal(p)
    changed = {i.ticket_id: i.status for i in j2.reconcile_after_restart()}
    assert changed == {"t1": "unknown", "t2": "abandoned"}
    assert j2.duplicate_block_reason("effect-1", idempotent=False, max_dispatches=1)
    assert [i.ticket_id for i in j2.unknown_intents("task")] == ["t1"]
    j2.resolve_unknown("t1", observed_ok=True, evidence="record observed Submitted")
    assert j2.get("t1").status == "known_ok"
    assert j2.duplicate_block_reason("effect-1", idempotent=False, max_dispatches=1)  # success: never resend


def test_audit_chain_detects_tampering(tmp_path):
    p = tmp_path / "j.sqlite"
    j = ActionJournal(p)
    for i in range(3):
        j.audit("evt", {"i": i})
    assert j.verify_audit_chain()
    j.close()
    con = sqlite3.connect(p)
    con.execute("UPDATE audit SET payload = '{\"i\": 99}' WHERE rowid = 2")
    con.commit()
    con.close()
    assert not ActionJournal(p).verify_audit_chain()


def test_task_state_persists(tmp_path):
    p = tmp_path / "j.sqlite"
    j = ActionJournal(p)
    j.save_task("task-a", "PAUSED", {"index": 2})
    j.close()
    assert ("task-a", "PAUSED", {"index": 2}) in ActionJournal(p).load_tasks()
