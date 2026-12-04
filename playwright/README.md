# artex-mcp-playwright

The upstream Microsoft `@playwright/mcp` 0.0.83 (the version the main ARTEX Dockerfile pins), headless Chromium, no wrapper code.
The npm tree is pinned by `package-lock.json` (integrity hashes) and installed with `npm ci --ignore-scripts`.

Started as `--headless --isolated --no-sandbox --browser chromium`: in-memory profile (nothing persists), no display, and Chromium's own
sandbox off because it needs user namespaces the locked-down container lacks. The container (later Kata) is the sandbox.

## Tools (25, verified by the smoke test)

`browser_navigate`, `browser_navigate_back`, `browser_snapshot`, `browser_take_screenshot`, `browser_click`, `browser_type`, `browser_fill_form`,
`browser_press_key`, `browser_hover`, `browser_drag`, `browser_drop`, `browser_select_option`, `browser_file_upload`, `browser_handle_dialog`, `browser_wait_for`,
`browser_find`, `browser_tabs`, `browser_resize`, `browser_emulate_media`, `browser_console_messages`, `browser_network_requests`, `browser_network_request`,
`browser_evaluate`, `browser_run_code_unsafe`, `browser_close`.

`browser_run_code_unsafe` and `browser_evaluate` run caller-supplied code; the container profile is what bounds them. The launcher may want to filter these by tool name.

## Capabilities and network

None. Needs a writable `/tmp` tmpfs that is **not** `noexec` (Chromium) and enough memory (2 GiB in `images.lock`). It must reach web targets, so
`--network none` is not usable: internal network with egress only through the ARTEX egress proxy (HTTP/HTTPS works through a CONNECT proxy; the launcher sets `PLAYWRIGHT_MCP_PROXY_SERVER`) or an L3 allowlist.
Without a network the image still starts and serves `tools/list`.

## Smoke test

`scripts/smoke.sh playwright`. Verified locally, plus a real `browser_navigate` to a local HTTP server inside a `--network none --read-only --cap-drop ALL` container (Chromium launched and returned the page title).

## Known gaps

The Chromium build is downloaded from Playwright's CDN by `playwright-core install` (Chrome for Testing 155.0.8059.12, playwright chromium v1247). The download itself carries no
published checksum, so the build **verifies the installed `chrome` and `chrome-headless-shell` binaries against SHA-256 values pinned in `tool.lock`** and fails on mismatch
(these values were computed from a build here, not from an upstream-published list; treat them as a tripwire, not as a vendor signature). Bumping `@playwright/mcp` means re-pinning them.
amd64 only. Proxy: set `PLAYWRIGHT_MCP_PROXY_SERVER` (upstream's own variable) from the launcher; not exercised here.
