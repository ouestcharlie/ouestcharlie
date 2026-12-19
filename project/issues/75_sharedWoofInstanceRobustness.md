# OEC-75: Shared Woof instance: version mismatch and missing request logs

#status:done

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

Origin: side findings of OEC-68 (log review of 2026-10-23). The host-side rendering bug is
fixed; these problems are Woof's own and can produce the same symptom ("the gallery shows
nothing").

## Context

Every `woof-bridge` started by a host connects to one shared Woof HTTP instance, found
through the discovery file (OEC-27). If no live instance exists, the bridge starts one from
its own environment. Problems seen:

1. **Version mismatch through the shared instance.** Whichever bridge starts Woof decides
   which Woof and Wally code runs. A bridge from an older packaged environment started an
   instance whose Wally reads index schema versions 3–5, while the library was at version 6.
   `search_photos` then failed with "Library index schema version 6 is not supported", and
   the gallery had nothing to show. A newer bridge connecting later reuses that instance
   without noticing. The same gap shows in development: a bridge does not restart Woof when
   the Woof code has changed, so testing a change needs a manual restart of the instance.
2. **No request-level logs.** `woof.log` records only session creation and termination, and
   the bridge only HTTP status lines. Woof cannot tell which host (`clientInfo.name`) made a
   session, nor which method or tool was called (`initialize`, `tools/call <tool>`,
   `resources/read <uri>`). This blocked attributing failures in OEC-68.
3. **`ui/message` not checked.** Upstream #1069 reports that the host accepts a view's
   `ui/message` (with `content` as an array) but may not post it to the chat. The indexing
   view's `sendMessage` (`gallery/src/components/IndexingProgress.svelte`) already sends an
   array, but its errors are swallowed ("best-effort"), so a dropped message goes unnoticed.

## Changes

Implemented on branch `feature/oec-75_sharedWoofInstanceRobustness` (ouestcharlie-woof).
Design documented in `woof_LLD.md` §2.2 (build check), §2.5 (logs), §4.1 (indexing view
reports) and in `woof_LLD_rationale.md` ("The newer build wins the shared daemon").

### 1. Bridge checks the instance build

- The discovery file records the daemon's build: `version`, `wallyVersion`, `fingerprint`,
  `editable`. A file without these fields (older Woof) reads as "unknown build".
- **Fingerprint** (editable installs only): SHA-256 of the *contents* of the Woof, Wally,
  Whitebeard and toolkit packages, `__pycache__` excluded (~15 ms). Content rather than
  mtimes: an edited development checkout differs although its version does not change.
  Editable install detected from PEP 610 `direct_url.json`. A packaged (deployed) install
  has no fingerprint (`null`): its version identifies its code.
- **Decision — restart vs refuse: the newer build wins.**

  | Running daemon vs this bridge | Action |
  |---|---|
  | Both editable, same fingerprint | Reuse |
  | No build info (older Woof) | Restart |
  | Older version | Restart |
  | Newer version | Reuse, with a warning |
  | Same version, bridge is an editable install with other code | Restart |
  | Same version, bridge and daemon packaged | Reuse |
  | Same version, bridge packaged, daemon editable | Reuse, with a warning |

  Refusing with an error on tool calls was not chosen: the bridge relays JSON-RPC
  unmodified and would have to parse and answer it, and the user would still have to stop
  the daemon by hand. The editable-only rule at equal versions avoids a restart loop
  between a development checkout and a released plugin of the same version.
- **Decision — instance busy indexing: never restart.** `/healthz` now returns the build
  and a `busy` flag (an indexing run running or cancelling); the bridge reuses a busy
  daemon with a warning, and a later connection restarts it once idle. A daemon without
  the flag (older Woof) counts as idle.
- **Restart**: under the startup lock, `POST /shutdown`, wait for the old pid to exit
  (`WOOF_RESTART_WAIT_SECONDS`, default 20 s, then proceed anyway), spawn from the bridge's
  own environment. The daemon now removes the discovery file on exit only if it still
  names its own pid, so a slow-exiting old daemon cannot delete its replacement's file.
  The lock timeout includes the restart wait.
- `woof-bridge --diagnose` prints this bridge's build, the daemon's build, and what the
  bridge would do. Bridge and daemon both log their build at startup.

### 2. Request logging in Woof

- FastMCP middleware, logger `woof.requests`, INFO:
  - once per MCP session (first time its `mcp-session-id` is seen; bounded memory of 512
    sessions): client name and version, protocol version;
  - per request: session (8 chars), client name, method, plus `tool=` for `tools/call` and
    `uri=` for `resources/read`.
- Never logged: arguments, results. Stateless protocol versions (no session header) log
  `session=-` and no session line. A failure inside the logger never breaks the request.

### 3. `sendMessage` check

- New `gallery/src/lib/hostCall.js` (`reportedHostCall`): awaits a host call; a throw or an
  `{isError: true}` result is logged to the console and reported. The indexing view uses it
  for `updateModelContext` and `sendMessage` (still skips `sendMessage` if the context update
  failed, as before).
- New route `POST /indexing/{session_id}/report` (indexing session auth): logs a WARNING in
  `woof.log`. Accepts only call `updateModelContext`/`sendMessage` and outcome
  `threw`/`isError`; detail truncated to 200 characters, control characters stripped.

### Consequences accepted

- A restart closes the old daemon's MCP sessions: another host connected to it loses its
  connection, and the bridge does not reconnect by itself (possible follow-up: bridge
  re-establishes the session by replaying the host's `initialize`).
- The first bridge started after this lands restarts any running daemon that predates the
  build info.

## Files touched

- `src/woof/build_info.py` (new), `discovery.py`, `bridge.py`, `__main__.py`: build in the
  discovery file, mismatch decision and restart, pid-guarded discovery removal.
- `src/woof/request_logging.py` (new), `mcp_server.py`: request logging middleware.
- `src/woof/http_server.py`, `indexing_session_manager.py`: `/healthz` build and `busy`,
  report route, `has_active()`.
- `gallery/src/lib/hostCall.js` (new), `lib/api.svelte.js`,
  `components/IndexingProgress.svelte`: reported host calls.
- Tests: `test_build_info.py`, `test_request_logging.py` (new), `test_bridge.py`,
  `test_discovery.py`, `test_asgi_app.py`, `test_indexing_session_manager.py`,
  `hostCall.test.js` (new), `IndexingProgress.test.js`; `tests_integration/fake_woof.py`
  records its build in the discovery file.
- Docs: `doc/design/woof_LLD.md`, `doc/design/woof_LLD_rationale.md`.

## Verification

- [x] Unit tests: decision matrix, restart of an idle older daemon, reuse while indexing,
  reuse of a newer daemon with a warning, pid-guarded removal, slow-exit fallback,
  `--diagnose` output, `/healthz` build and `busy`, report route validation and
  truncation, request log lines without arguments, one session line per session,
  `reportedHostCall` outcomes, indexing view reporting a rejected `sendMessage`.
  Packaged install has no fingerprint. (398 Python tests incl. integration, 205 gallery
  tests, ruff and mypy clean.)
- [ ] Start an instance from an older Woof version, then connect a newer bridge: the
  mismatch is detected and handled as specified, never silently reused.
- [ ] In a dev install, change a Woof source file and open a new chat: the bridge restarts
  Woof (if idle) without a manual restart.
- [ ] `woof.log` shows the client name per session and the method / tool per request.
- [ ] An indexing run's completion message appears in the chat, or a logged error explains
  why not (current Claude Desktop).
