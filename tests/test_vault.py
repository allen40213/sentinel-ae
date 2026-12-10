from datetime import datetime, timedelta, timezone

import pytest

from sentinel_ae.memory.vault import Vault, VaultPolicyError


@pytest.fixture
def vault(tmp_path):
    v = Vault(tmp_path / "vault")
    yield v
    v.close()


def ck(v, tid="task-a", goal="Fill timesheet"):
    return v.save_checkpoint(task_id=tid, goal=goal, state="PAUSED", completed=["set-project"],
                             unresolved=["submit-record: unknown"], next_step="Submit", app="fixture")


def test_preferences_roundtrip_and_human_readable(vault):
    p = vault.save_preferences({"speak": True, "font_point_size": 14})
    assert vault.load_preferences() == {"speak": True, "font_point_size": 14}
    text = p.read_text()
    assert text.startswith("---\n") and "approval: user_approved" in text and "font_point_size" in text


def test_checkpoint_has_required_metadata_and_is_searchable(vault):
    from sentinel_ae.memory.vault import REQUIRED_META
    ck(vault)
    meta = vault.load_checkpoint("task-a")
    assert all(k in meta for k in REQUIRED_META)
    assert vault.search("timesheet") == [("tasks/task-a/checkpoint.md", "checkpoint")]


def test_delete_removes_file_index_and_evidence(vault):
    p = ck(vault)
    vault.add_evidence("ev-1", "task-a", "receipt for submit")
    vault.add_evidence("ev-2", "task-b", "other")
    vault.delete_task("task-a")
    assert not p.exists()
    assert vault.search("timesheet") == []
    assert vault.evidence_for("task-a") == [] and len(vault.evidence_for("task-b")) == 1


def test_index_is_rebuildable_from_markdown(vault):
    ck(vault)
    vault._db.execute("DELETE FROM docs")
    assert vault.search("timesheet") == []
    assert vault.rebuild_index() == 1
    assert vault.search("timesheet")


def test_credential_like_text_refused(vault):
    with pytest.raises(VaultPolicyError):
        ck(vault, goal="log in with password: hunter2")


def test_sensitive_memory_disabled_without_verified_encryption(tmp_path):
    v = Vault(tmp_path / "v2")
    if v.encryption != "verified":
        assert not v.sensitive_memory_enabled
        with pytest.raises(VaultPolicyError):
            v._guard("sensitive", "anything")


def test_retention_purges_old_task_notes(vault):
    ck(vault)
    later = datetime.now(timezone.utc) + timedelta(days=31)
    assert vault.purge_expired(now=later) == ["task-a"]
    assert vault.list_checkpoints() == []


def test_invalid_task_id_rejected(vault):
    with pytest.raises(VaultPolicyError):
        ck(vault, tid="../escape")
