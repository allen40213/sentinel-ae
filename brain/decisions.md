# Decision log

Newest first. Give the date, the choice and the reason. Longer records are in [docs/decisions](../docs/decisions/).

- 2026-12-24: **Windows app control before Mac.** Testing will happen on Windows. This changes the earlier plan, where Mac (C1) came first.
- 2026-12-24: **Save passwords and payment details in locked storage.** Allen wants them remembered. Fingerprint, face or PIN unlocks them, because a spoken password can be overheard. This does not change the PRD rule that secrets stay out of normal memory.
- 2026-12-24: **Local model or own key, chosen by the person.** Local stays the default, as in ADR 0001 and 0002.
- 2026-12-24: **Reuse proven open-source parts.** Building on work that already works is faster than writing everything new.
- 2026-12-24: **Use the `brain/` folder.** Tools read only the pages a task needs, so context carries across sessions.
