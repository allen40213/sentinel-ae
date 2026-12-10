import threading
import time

import pytest

from sentinel_ae.core import ExecutionLease, InputSource, LeaseError, SystemClock


def test_only_one_task_holds_lease(clock):
    lease = ExecutionLease(clock)
    lease.acquire("a")
    with pytest.raises(LeaseError):
        lease.acquire("b")


def test_ticket_single_use(clock):
    lease = ExecutionLease(clock)
    lease.acquire("a")
    t = lease.issue_ticket("a", "s1")
    lease.redeem(t.ticket_id, "a")
    with pytest.raises(LeaseError):
        lease.redeem(t.ticket_id, "a")


def test_ticket_expires(clock):
    lease = ExecutionLease(clock)
    lease.acquire("a")
    t = lease.issue_ticket("a", "s1")
    clock.advance(2.5)
    with pytest.raises(LeaseError):
        lease.redeem(t.ticket_id, "a")


def test_ticket_bound_to_task(clock):
    lease = ExecutionLease(clock)
    lease.acquire("a")
    t = lease.issue_ticket("a", "s1")
    with pytest.raises(LeaseError):
        lease.redeem(t.ticket_id, "b")


# --- ADR 0002: input attribution -----------------------------------------

def test_sentinel_ui_input_does_not_pause(clock):
    lease = ExecutionLease(clock)
    lease.acquire("a")
    t = lease.issue_ticket("a", "s1")
    # A screen reader user reads and answers the confirmation.
    for _ in range(20):
        assert lease.on_user_input(InputSource.SENTINEL_UI) is False
    lease.redeem(t.ticket_id, "a")


@pytest.mark.parametrize("source", [InputSource.TARGET, InputSource.OTHER])
def test_other_input_pauses_and_cancels_tickets(clock, source):
    lease = ExecutionLease(clock)
    lease.acquire("a")
    t = lease.issue_ticket("a", "s1")
    assert lease.on_user_input(source) is True
    with pytest.raises(LeaseError):
        lease.redeem(t.ticket_id, "a")
    with pytest.raises(LeaseError):
        lease.issue_ticket("a", "s2")


def test_resume_requires_reacquire(clock):
    lease = ExecutionLease(clock)
    lease.acquire("a")
    lease.on_user_input(InputSource.TARGET)
    lease.acquire("a")  # coordinator reacquires after fresh observation
    lease.issue_ticket("a", "s2")


# --- stop -----------------------------------------------------------------

def test_stop_blocks_input_and_releases_held_keys(clock):
    lease = ExecutionLease(clock)
    released = []
    lease.on_stop_release_inputs(lambda: released.append("modifiers"))
    lease.acquire("a")
    t = lease.issue_ticket("a", "s1")
    assert lease.stop() == []
    assert released == ["modifiers"]
    with pytest.raises(LeaseError):
        lease.redeem(t.ticket_id, "a")
    with pytest.raises(LeaseError):
        lease.acquire("a")


def test_stop_never_raises_when_release_fails(clock):
    lease = ExecutionLease(clock)

    def broken():
        raise OSError("helper gone")

    lease.on_stop_release_inputs(broken)
    lease.acquire("a")
    failures = lease.stop()
    assert len(failures) == 1 and "helper gone" in failures[0]
    assert lease.stopped


def test_stop_latency_without_model():
    """Logic-only timing. The release gate (p95 < 250 ms) must still be
    measured on each platform with real helpers."""
    lease = ExecutionLease(SystemClock())
    lease.acquire("a")
    samples = []
    for _ in range(200):
        lease.clear_stop()
        lease.acquire("a")
        start = time.perf_counter()
        lease.stop()
        samples.append(time.perf_counter() - start)
    samples.sort()
    assert samples[int(len(samples) * 0.95)] < 0.25


def test_stop_from_another_thread_blocks_dispatch(clock):
    lease = ExecutionLease(clock)
    lease.acquire("a")
    t = lease.issue_ticket("a", "s1")
    th = threading.Thread(target=lease.stop)
    th.start()
    th.join()
    with pytest.raises(LeaseError):
        lease.redeem(t.ticket_id, "a")
