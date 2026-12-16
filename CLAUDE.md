# Notes for an AI assistant continuing WinShoo

- The owner writes Persian; always reply in Persian, in plain full sentences.
- Read `docs/PROJECT.md` first: it holds every rule and decision the owner made (XP, medals, levels, subscription, anti-cheat, scenarios, panels). `docs/HISTORY.md` lists how the project evolved.
- The app is a single static file `index.html` (+ `img/`, `lib/`). No backend yet; state lives in localStorage under key `winclub-demo-vNN`. Bump the number whenever the seed/data shape changes (and update the tests' `K=` constant).
- Script-level variables (`S`, `W`, `auth`) are not global: in Playwright read state through localStorage, not `page.evaluate('S')`.
- Every change: syntax-check the last `<script>` with `node --check`, run `tests/test_regression.py`, `tests/test_full_game_and_links.py` and `tests/test_mobile_audit.py`, then commit and push `main` (GitHub Pages serves it at https://mahboubmv93-lab.github.io/winshoo/).
- Keep the noir red/black look of `design/mockups`. Sidebars sit on the left. Mobile must not overflow at 390px.
- Do not copy text or images from whitesho.com; only role names/teams were taken from it.

## Real server (Dec 16 2026)
- `server/server.js` (no deps) serves index.html with the main script held as `#wsmain`; `ws-client.js` loads `/api/state`, then runs it. The page detects server mode with `window.__WS`.
- The main script is wrapped in a block, so the client reaches page variables through `window.__WSB` (S, W, render, toast, save, auth).
- `save()` -> `wsSave()` -> diff vs last server copy -> `/api/sync` ops `{c,k,v}`; `server/rules.js` checks each op. Keep rules in sync with any new mutation in index.html, then run `tests/test_server_e2e.py` and `tests/test_server_crawl.py`.
- Demo (GitHub Pages, artifact, file://) still uses localStorage.
