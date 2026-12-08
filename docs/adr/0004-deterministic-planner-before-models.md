# ADR 0004: Deterministic planner ships before model planning

Status: accepted (development preview)

M2 requires the broker and stop path before autonomous control. The preview's planner is model-free:
it parses `describe` or `Field=value; ...; submit`, resolves exact field labels in the observation, and
builds a bounded plan. The local inference client, prompt delimiting, and strict proposal schema exist
(`inference.py`), and model proposals go through the same broker, which ignores risk hints that lower
risk. Wiring model planning into the coordinator waits for a pinned local model manifest and evaluation.
Deviation from the PRD's agent roles: introspection, compliance mapping, and remediation are
deterministic modules (`scene.py`, `scene.findings`, `planner.py`) in this preview.
