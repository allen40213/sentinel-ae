# ADR 0001: Build the safety core before and alongside native feasibility

Status: Accepted  
Date: December 10, 2026

## Context

The roadmap listed M1 (native feasibility on macOS, Windows, and Linux) before M2 (contracts, broker, confirmation, stop, journal). M1 needs three native toolchains (Swift, C++/WinRT, Rust) and access to three test machines. M2 is pure Python with no native dependency. AGENTS.md also requires contracts, policy gates, and the stop path before any autonomous control.

Waiting for all three native spikes before writing the broker leaves the most safety-critical code untested for the longest time, and lets native adapters grow their own ad hoc contracts.

## Decision

Start M2's platform-independent safety core first and run it in parallel with M1. The core covers typed contracts, risk classification in code, approval challenge binding, a single execution lease, a model-free stop path, the task state machine, and a durable action journal. Native adapters must target these contracts.

## Consequences

- Safety invariants get executable tests before any input reaches a real application.
- No platform requirement changes. All three operating systems remain required for general release.
- M2 cannot be marked complete until the broker is exercised through real adapters and the stop latency gate is measured on each platform. Pure-Python tests prove logic, not platform timing.

## Evidence

The initial test suite in `tests/` runs on any OS with Python 3.11+ and Pydantic 2, with no model, browser, or native helper.
