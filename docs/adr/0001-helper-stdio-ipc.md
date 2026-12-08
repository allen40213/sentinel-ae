# ADR 0001: Native helpers are child processes speaking JSON lines over stdio

Status: accepted (development preview)

Native capture, accessibility, and input run in per-OS helpers (Swift on macOS, C++/WinRT on Windows,
Python/GObject on Linux) launched by the coordinator. They use stdin/stdout JSON lines rather than a
localhost TCP or HTTP port.

- No listening socket, so other local processes cannot send input commands.
- The coordinator sends a fresh per-session HMAC key in `hello`. Helpers independently verify every
  dispatch ticket: MAC, current lease token/epoch, at most 5 s lifetime, single use, and current
  observation epoch. A compromised coordinator component without the key cannot drive input.
- Stop is fire-and-forget (`revoke`, `release_all_input`) and does not wait behind an in-flight request.
- Rejected: localhost FastAPI between coordinator and helpers (port exposure, extra auth surface).
