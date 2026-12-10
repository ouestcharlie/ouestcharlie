# OEC-75: Shared Woof instance: version mismatch and missing request logs

#status:draft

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

## Proposed changes (to spec)

1. **Bridge checks the instance version.** The discovery file records the running Woof
   version (and the Wally version it ships). A bridge finding a live instance with a
   different version either asks it to shut down (when idle) and starts its own, or logs a
   clear warning and returns an explicit error on tool calls. To decide: restart vs refuse,
   and how to handle an instance busy indexing. For an editable (dev) install, a version
   string is not enough: compare a fingerprint of the Woof source (for example the newest
   mtime or a hash of the package files), so a code change triggers a restart.
2. **Request logging in Woof.** One INFO line per MCP session with `clientInfo.name` and
   version, and one line per request with the method, plus the tool name for `tools/call`
   and the URI for `resources/read`. No arguments or paths in the log.
3. **`sendMessage` check.** Log (instead of ignoring) a failed `sendMessage` /
   `updateModelContext` in the indexing view, and check by hand that "Indexing complete."
   reaches the chat on current Claude Desktop.

## Files likely touched

- `ouestcharlie-woof/src/woof/bridge.py`, `discovery.py`: version in discovery file, check
  on connect.
- `ouestcharlie-woof/src/woof/asgi_server.py` / `mcp_server.py` / `logging_setup.py`:
  request logging.
- `ouestcharlie-woof/gallery/src/components/IndexingProgress.svelte`: error logging.

## Verification

- Start an instance from an older Woof version, then connect a newer bridge: the mismatch is
  detected and handled as specified, never silently reused.
- In a dev install, change a Woof source file and open a new chat: the bridge restarts Woof
  (if idle) without a manual restart.
- `woof.log` shows the client name per session and the method / tool per request.
- An indexing run's completion message appears in the chat, or a logged error explains why
  not.
