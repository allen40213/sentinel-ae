# Conventions

Entries marked "Allen" are the product owner's choices. Entries marked "code" describe what the repository already does. "Assumed" means a tool added it and Allen has not confirmed it.

## How Sentinel talks to people

- 2026-12-24, Allen: Each person chooses how much Sentinel says during a task: every step, key moments, or only the result.
- 2026-12-24, Allen: Each person chooses the style, such as short and direct or warm and friendly.
- 2026-12-24, Allen: The voice must sound natural.

| Love | Reject |
| --- | --- |
| A natural voice | A robotic voice, like an old computer game |
| Reading what the person selected, in their order | Reading the whole screen from top to bottom |
| Explaining what something means | Only repeating what is on the screen |
| "I tried another way. It did not work." | Saying "done" without proof (assumed) |
| "Want me to change this for you?" | Changing settings without asking (assumed) |

## Using other people's work

- 2026-12-24, Allen: Build on proven, highly rated open-source projects. Take the parts that work and combine them, rather than whole projects.
- Check the license and give credit in [CREDITS](../CREDITS.md).
- 2026-12-24, Allen: When a part cannot be used directly, study how it works and write our own.
- See [SKYDIVE-FEATURES](../docs/research/SKYDIVE-FEATURES.md) for parts already reviewed.

## Code (code, checked 2026-12-24)

- JavaScript modules: `.mjs` on the server, `.jsx` for React, `.mjs` or `.js` for browser helpers. The Mac helper is Swift.
- Server files use lowercase words with hyphens (`search-window.mjs`). React components use `PascalCase.jsx`, hooks use `useName.jsx`, and browser helpers use lowercase names.
- Check data from models, pages and requests with `zod` before using it.
- Comments are short and explain why, not what.
- Tests live in `test/<area>.test.mjs` and use Node's built-in test runner. `scripts/smoke-*.mjs` try real behavior.
- Run `npm test` and `npm run build` before asking for review. Say what was not tested.

Allen has not given code-style likes or dislikes. Follow the surrounding code, and add new choices here as they come up.
