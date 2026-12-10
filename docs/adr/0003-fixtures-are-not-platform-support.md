# ADR 0003: Fixtures are labelled and never counted as platform support

Status: accepted

`SyntheticNativeFixture` and the web fixture report `is_fixture=true` and backend `fixture-*`. The Qt
native fixture is a real application observed through the real OS helper, so only runs through a
native helper count as native evidence in [STATUS.md](../STATUS.md). Fake external services record
submissions in memory or a local JSON file so tests can assert exactly-once effects.
