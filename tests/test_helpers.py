"""Linux helper protocol: independent ticket enforcement (runs without an AT-SPI bus)."""

import json
import subprocess
import sys

import pytest

from sentinel_ae.broker import ExecutionLease, ticket_mac
from sentinel_ae.contracts import DispatchTicket
from sentinel_ae.helpers.linux_helper import Helper

KEY = b"k" * 32


def ticket(lease, **kw):
    t = DispatchTicket(ticket_id=kw.get("tid", "t1"), task_id="task", step_id="s", digest="d" * 64, lease_token=lease[0],
                       lease_epoch=lease[1], issued_ns=0, expires_ns=kw.get("exp", 2_000_000_000), idempotent=True, mac="0" * 64)
    t.mac = ticket_mac(KEY, t)
    return t.model_dump()


@pytest.fixture
def helper():
    h = Helper()
    h.handle({"op": "hello", "key": KEY.hex(), "protocol": 1})
    h.handle({"op": "lease", "token": "tok", "epoch": 3})
    return h


def test_helper_rejects_forged_mac(helper):
    t = ticket(("tok", 3))
    t["step_id"] = "other"
    with pytest.raises(PermissionError, match="MAC"):
        helper.verify_ticket(t)


def test_helper_rejects_revoked_lease_and_reuse(helper):
    t = ticket(("tok", 3))
    helper.verify_ticket(t)
    with pytest.raises(PermissionError, match="already used"):
        helper.verify_ticket(t)
    helper.handle({"op": "revoke"})
    with pytest.raises(PermissionError, match="lease"):
        helper.verify_ticket(ticket(("tok", 3), tid="t2"))


def test_helper_rejects_overlong_ticket(helper):
    with pytest.raises(PermissionError, match="lifetime"):
        helper.verify_ticket(ticket(("tok", 3), exp=60_000_000_000))


def test_helper_requires_hello():
    with pytest.raises(PermissionError):
        Helper().handle({"op": "capabilities"})


def test_helper_capability_report_is_complete_and_unvalidated(helper):
    from sentinel_ae.contracts import CapabilityReport
    rep = CapabilityReport.model_validate(helper.handle({"op": "capabilities"})["report"])
    assert rep.os_family == "linux" and not rep.is_fixture
    assert all(not c.validated_on_target for c in rep.capabilities)


def test_python_and_helper_mac_inputs_agree():
    lease = ExecutionLease()
    tok = lease.acquire("x")
    t = ticket((tok, lease.epoch))
    h = Helper()
    h.handle({"op": "hello", "key": KEY.hex(), "protocol": 1})
    h.handle({"op": "lease", "token": tok, "epoch": lease.epoch})
    h.verify_ticket(t)


def test_helper_subprocess_roundtrip():
    p = subprocess.run([sys.executable, "-m", "sentinel_ae.helpers.linux_helper"], text=True, capture_output=True, timeout=30,
                       input="\n".join(json.dumps(m) for m in [
                           {"id": 1, "op": "capabilities"},
                           {"id": 2, "op": "hello", "key": KEY.hex(), "protocol": 1},
                           {"id": 3, "op": "dispatch", "ticket": ticket(("nope", 1)), "step": {"kind": "invoke"}, "node_id": "n"},
                           {"id": 4, "op": "shutdown"}]) + "\n")
    out = [json.loads(x) for x in p.stdout.splitlines()]
    assert out[0]["ok"] is False and "hello" in out[0]["error"]
    assert out[1]["ok"] is True
    assert out[2]["ok"] is False and "lease" in out[2]["error"]
