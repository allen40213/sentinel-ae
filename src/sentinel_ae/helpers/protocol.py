"""Helper IPC: newline-delimited JSON over the stdio pipes of a child process the
coordinator spawned (see docs/adr/0003-helper-ipc-stdio.md).

Only the parent holds the pipe ends, so the channel is private to the current
user's process pair. The helper still validates schema, ticket MAC, single use,
lease token/epoch, ticket lifetime bound and the observation epoch of the node.
"""

from __future__ import annotations

PROTOCOL_VERSION = 1
MAX_LINE = 8 * 1024 * 1024
MAX_TICKET_LIFETIME_NS = 5_000_000_000

OPS = {
    "hello",          # {key: hex, protocol: 1} -> {helper, version, os, session}
    "capabilities",   # -> CapabilityReport json
    "observe",        # {task_id, target: {app_name|pid|bundle_id}, budget} -> observation payload
    "lease",          # {token, epoch} -> ok
    "revoke",         # -> ok (stop path; invalidates lease)
    "dispatch",       # {ticket, step: {kind, params}, node_id, scene_revision} -> receipt
    "release_all_input",
    "capture",        # {node_id?} -> {png_b64, width, height, scale, age_ms}
    "ocr",            # macOS Vision only
    "shutdown",
}
