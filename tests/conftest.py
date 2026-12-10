import pytest

from sentinel_ae.adapters.fixture_native import FakeExternalService, SyntheticNativeFixture
from sentinel_ae.broker import ActionBroker
from sentinel_ae.clock import FakeClock
from sentinel_ae.coordinator import TaskRunner
from sentinel_ae.journal import ActionJournal


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def service():
    return FakeExternalService()


@pytest.fixture
def journal(tmp_path):
    j = ActionJournal(tmp_path / "journal.sqlite")
    yield j
    j.close()


@pytest.fixture
def broker(journal, clock):
    return ActionBroker(journal, clock=clock)


@pytest.fixture
def fixture(broker, clock, service):
    return SyntheticNativeFixture(broker.verifier(), clock=clock, service=service)


@pytest.fixture
def events():
    return []


@pytest.fixture
def runner(broker, fixture, clock, events):
    return TaskRunner(broker, fixture, clock=clock, on_event=lambda k, p: events.append((k, p)))
