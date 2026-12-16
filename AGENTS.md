# Smart Oil Gauge MCP: agent instructions

Shared rules (pull before work, tests and lint, secrets, commit attribution)
live in the global `~/.config/agents/AGENTS.md`. If that file is not loaded
(cloud or CI sessions), the short version is: `git pull --ff-only` first, run
the tests below before committing, never commit secrets, and end agent commits
with a `Co-Authored-By: <Tool> (<model>) <email>` trailer.

## Which coding agent

Claude Code with Sonnet for small fixes (a renamed JSON field, a changed
login form). Opus 5.5 for multi-file or auth/session changes. Grok Build is
the second opinion.

## Repo specifics

- Setup: `python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt`.
  Re-run the install after a pull that touches `requirements.txt`.
- Tests: `.venv/bin/python -m pytest` (CI runs the same suite).
- Lint: `ruff check src tests`.
- Live check against the real account: `.venv/bin/python src/smart_oil_gauge_mcp.py --check`.
  Output is the owner's real tank data; do not paste it into commits, issues,
  fixtures or docs.

## Layout

- `src/client.py`: sync httpx client for app.smartoilgauge.com. Logs in with
  the web form (`login.php` + `ccf_nonce`), then calls
  `ajax/main_ajax.php` actions `get_tanks_list` and `get_graph_data`. The
  PHPSESSID cookie lives in memory; on "Access Denied" it logs in once more.
- `src/parse.py`: turns responses into tool results. Estimates and the 96 h
  offline rule mirror the web app's JavaScript, so numbers should match the
  site.
- `src/smart_oil_gauge_mcp.py`: MCP server (mcp v2, stdio) with two
  read-only tools, `get_tank_status` and `get_usage_history`. Credentials
  come from `SMARTOILGAUGE_USERNAME` / `SMARTOILGAUGE_PASSWORD` in the
  environment, then the repo-root `.env` (gitignored), then `~/.env`.
- `src/report.py`: the summary email (`--summary` prints it, `--send-summary`
  sends it to `WEEKLY_SUMMARY_EMAIL` via `/usr/sbin/sendmail`). The body
  format is versioned (`format: smart-oil-gauge-summary/v1`) because a bot
  parses it; bump the version if keys are renamed or removed.
- `scripts/install-launchd.sh`: installs the weekly launchd job
  (`local.smart-oil-gauge.weekly-summary`, logs in `logs/`).
- `tests/fixtures/`: synthetic responses in the site's shape. Never real data.

## Used by mcp-gateway

Rob's MCP clients reach the tank through the gateway on the Mini
(`mcp-mini.firetire.org/smart-oil`, `servers/smart_oil.py` in
`the-mace/mcp-gateway`), not the stdio server here. The gateway loads this
repo's `src/client.py` and `src/parse.py` by path and uses the repo `.env`
login, so these are a contract: `SmartOilClient(username, password)` with
`get_tanks()` and `get_graph_data(tank)`, `SmartOilError` (and its
subclasses), `parse.tank_status(tank, now)` and
`parse.usage_history(tank, graph, include_daily_levels)`. Keep both files
importable with only httpx and the standard library.
`tests/test_gateway_contract.py` checks that surface here, loading both
files by path the way the gateway does; update it with
`servers/smart_oil.py` if the gateway starts using more. The gateway's own
CI only runs on gateway pushes, so after changing them still run its
`tests/test_smart_oil.py` and restart the gateway.

## When the site changes

There is no official free API, so this breaks if Smart Oil Gauge changes the
login form or the ajax JSON. Confirm the new shape from the browser's
network tab (or the upstream Home Assistant integrations listed in the
README) rather than guessing, update the fixture to the new shape with
synthetic values, and check `--check` output against app.smartoilgauge.com
by hand before calling it fixed.

## Guardrails

- Read-only. Do not add calls that change account settings, alerts or orders.
- Never print or log the password or the PHPSESSID cookie.
- No on-disk session or data cache unless Rob asks for one.
- The summary address lives only in the gitignored `.env`. Never put a real
  address in code, tests, docs or the plist.
