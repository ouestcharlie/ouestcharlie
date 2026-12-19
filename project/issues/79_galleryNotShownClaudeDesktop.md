# OEC-79: Claude Desktop chat does not show the gallery although `browse_gallery` succeeds

#status:draft

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

## Context

In Claude Desktop (macOS, chat), `browse_gallery` returns a normal result and the
assistant replies as if the gallery were displayed, but no gallery appears in the
conversation. There is no error anywhere the user can see. Several app restarts do not
help.

### Setup when it was seen

- Woof was registered **twice** in the same Claude Desktop:
  1. a manually configured local stdio server (`claude_desktop_config.json`, command
     `woof-bridge`), and
  2. the server bundled in the `woof-photo-workflows` plugin ([OEC-74](74_woofPluginWithMcpServer.md)).
- Both expose the same 8 tools and both `woof-bridge` processes connect to the **same
  shared Woof HTTP instance** (OEC-27).
- The Desktop app now relays local MCP servers through a component that logs
  `[localMcpBridge] announcing <server>: 8 tool(s)` for both registrations. Tool calls go
  through that relay.

### What the logs show

Claude Desktop logs (`~/Library/Logs/Claude/`):

- **Per-server log of the manual server (`mcp-server-<name>.log`).** No `tools/call` has been
  logged there since mid-October 2026, although the tools are used daily. Tool calls through
  the relay are no longer written to per-server logs, so these logs cannot show which
  registration the model called.
- **`resources/read`** (the host fetching `ui://gallery/ouestcharlie`) appears in that log
  on several days up to the day before the failure, but **not once on the day of the
  failure**.
- **The plugin-bundled server has no per-server log at all**, so a `resources/read` sent to
  it would leave no trace.
- **`main.log` and `claude.ai-web.log`** have no error or warning about the MCP App frame,
  the CSP or the `ui/*` handshake.

Woof / Wally logs (`~/Library/Logs/ouestcharlie/`):

- On the day of the failure, the gallery media proxy
  (`/gallery/{session_id}/media/thumbnail/...` and `/media/previews/...`, served only to a
  gallery view) received requests in several bursts (one or two thumbnail grids plus one
  preview each), all `200 OK`. These are most likely from a **VS Code chat** session
  (Claude Code extension), where the gallery did show, at about the same time and against the
  same shared Woof instance. So far nothing indicates that a gallery view loaded in Claude
  Desktop that day. Woof's logs cannot confirm which host made the requests (see below).
- The day before, such a burst happened in the same second as a logged `resources/read`,
  which is the expected sequence for a working render.
- `woof.log` has no request-level entries (no tool name, no `clientInfo`), which is the gap
  described in [OEC-75](75_sharedWoofInstanceRobustness.md) item 2. It blocks attribution
  here too: with Claude Desktop and VS Code sharing one Woof instance, the log cannot tell
  their requests apart. (Since added by OEC-75; see "Session with Woof request logging"
  below.)

The gallery works in VS Code chat with the same Woof instance, so Woof, Wally and the
gallery code all work. The failure is specific to how Claude Desktop handles the
tool's view.

Side findings in the same logs:

- `woof-bridge` got `400 Bad Request` from `POST /mcp/` right after Woof terminated idle
  sessions, then reconnected with a new session ID. It recovers by itself, but it fits the
  shared-instance robustness work in OEC-75.
- `get_summary` failed because the model passed a filter node with two keys
  (`{"tags": ..., "mediaType": ...}`) instead of `{"all": [...]}`. Wally's error message is
  correct. Check whether the `get_summary` tool description and the browse skill show the
  `all`/`any` form clearly enough.

### Code checked

- `browse_gallery` (and the indexing tool) declare `app=AppConfig(resource_uri="ui://gallery/ouestcharlie")`.
  fastmcp 4.1.4 emits only the nested `_meta.ui.resourceUri` key, not the deprecated flat
  `_meta["ui/resourceUri"]`.
- The resource is served with `text/html;profile=mcp-app` and a CSP listing Woof's server
  URLs as `resourceDomains` / `connectDomains`.

Nothing in Woof changed in a way that explains the regression on its own.

### Known upstream reports (similar symptoms)

- **Reported for this issue:**
  [anthropics/claude-ai-mcp#1435](https://github.com/anthropics/claude-ai-mcp/issues/1435)
  (2026-12-16): MCP Apps view never renders for a plugin-bundled local MCP server in Claude
  Desktop chat, because the chat-window client never connects to the server.

- [anthropics/claude-ai-mcp#729](https://github.com/anthropics/claude-ai-mcp/issues/729):
  local stdio server with an MCP Apps view renders text only in Claude Desktop. The host no
  longer sends `resources/read`, and the reporter suspects the local-server bridge drops
  `_meta.ui.resourceUri`. This matches the missing `resources/read`.
- [claudeissues #66431](https://claudeissues.com/issue/66431-plugin-bundled-mcp-server-is-double-registered-in-cowork-interactive-mcp-ui-app):
  a plugin-bundled server registered twice. Its UI renders only through one of the two
  registrations, and calls through the plugin-namespaced one show text only. This matches
  our double registration.
- [anthropics/claude-ai-mcp#165](https://github.com/anthropics/claude-ai-mcp/issues/165) and
  [modelcontextprotocol/ext-apps#482](https://github.com/modelcontextprotocol/ext-apps/issues/482):
  `resources/read` succeeds, but the iframe is never mounted or `ui/initialize` never
  starts.
- [anthropics/claude-ai-mcp#1180](https://github.com/anthropics/claude-ai-mcp/issues/1180):
  MCP Apps are not rendered in Projects chats.
- [claudeissues #53535](https://claudeissues.com/issue/53535-bug-plugins-remote-mcp-server-shadowed-with-no-ops-when-a-disabled-but-installed):
  an MCP server from a Desktop extension shadows a plugin server with the same name.

### Retest with a single registration (same day, ~30 min later)

The manual config entry was removed, so only the plugin-bundled server remained. Claude
Desktop (version 19.9903.1) was fully quit and relaunched. The gallery **still did not show**.

- Desktop started only `plugin:woof-photo-workflows:ouestcharlie-woof` (PyPI
  `ouestcharlie-woof` 0.18.2 via `uv tool run`) and announced its 8 tools through
  `localMcpBridge`. No errors or warnings about MCP or the app frame.
- The plugin's bridge reused the shared Woof instance, which already served the gallery
  correctly to VS Code. It sent 4 MCP requests about 15 s apart after the session was set up.
  Two of them made Woof call Wally (consistent with `search_photos` / `browse_gallery`).
  The other two had no Wally call; they could be `list_libraries` or a `resources/read`,
  but the logs cannot tell which.
- **No gallery media requests at all** after the relaunch, so no gallery view loaded in
  Desktop.

This **rules out hypothesis A** (double registration) as the sole cause. The failure
remains with a single, plugin-bundled registration.

### Session with Woof request logging (after OEC-75)

Same setup (plugin only, config entry removed), with a Woof build that logs every MCP
request with the client name ([OEC-75](75_sharedWoofInstanceRobustness.md) item 2). The
gallery again did not show. `woof.log` for the Desktop session:

```
initialize   client=local-agent-mode-plugin:woof-photo-workflows:ouestcharlie-woof 1.0.0  protocol=2025-11-25
tools/list
tools/call list_libraries
tools/call list_search_fields
tools/call get_summary
tools/call search_photos (x2)
tools/call browse_gallery
(then only bridge keepalives)
```

- **No `resources/read` after `browse_gallery`**: the host never fetched the view. The
  failure is before rendering, not in the iframe.
- **No `resources/list` in the whole session.** The manually configured server, in earlier
  sessions, got `resources/list` at every start (Desktop per-server log) and
  `resources/read` when the gallery showed. For the plugin-bundled server the host never
  even enumerates resources, so it never learns about `ui://gallery/ouestcharlie`.
- **The client name shows a different host component.** Desktop runs plugin MCP servers
  under its "local agent mode" manager (`LocalAgentModeSessionManager` in `main.log`),
  not the manager that runs servers from `claude_desktop_config.json`.
- All tool calls succeeded, including `browse_gallery`.

This points to a new top suspect, hypothesis E below: **Claude Desktop does not render MCP
App views for plugin-bundled servers.** It matches upstream #66431 (the plugin-namespaced
registration of a server shows text only) and the timeline: the gallery last showed through
the config-file server, and the failures started once the plugin was installed. The retest
above predates the request logging, so it is not certain it went through exactly the same
path.

### Confirmed: the gallery is fetched by a separate chat-window session

Plugin uninstalled, Woof installed as a desktop extension (`.mcpb`), Claude Desktop chat:
**the gallery shows.** `woof.log` shows two MCP sessions to the same Woof instance:

| Session | Client | Requests |
|---|---|---|
| 1 | `claude-ai 0.1.0` | `tools/list`, `prompts/list`, `resources/list` at start; `resources/read uri=ui://gallery/ouestcharlie` 2 s after `browse_gallery` |
| 2 | `local-agent-mode-OuEstCharlie Woof 1.0.0` | `tools/list`; all tool calls (`search_photos`, `browse_gallery`) |

So in Claude Desktop chat, the model's tool calls and the MCP App rendering go through
**different MCP connections**:

- the model calls tools through a "local agent mode" session;
- the chat window has its own client (`claude-ai`), which lists the server's resources at
  start and reads the view after a tool result that declares `_meta.ui.resourceUri`.

For the plugin-bundled server, every logged session (two days, several chats) has only the
`local-agent-mode-plugin:…` client: **the chat-window client never connects to it**, so
nothing lists or reads the view. This confirms hypothesis E and explains it.

This is consistent with the Claude docs quoted in [OEC-74](74_woofPluginWithMcpServer.md)
Finding 0 ("A plugin's local MCP server runs in Cowork and Claude Code, not in chat"), with
a nuance: the plugin server's *tools* do work in Desktop chat (through local agent mode);
only the chat-window client, and therefore the MCP App, is missing.

The split also relies on Woof's single shared instance: the gallery session created by
`browse_gallery` on connection 2 is served to the view fetched on connection 1. With one
Woof process per connection this would fail (unknown gallery session). Worth a line in
`woof_LLD_rationale.md` ("One daemon behind a stdio bridge").

### Relation to woof#76

[ouestcharlie-woof#76](https://github.com/ouestcharlie/ouestcharlie-woof/issues/76) had the
same symptom (chat fine, gallery shown randomly or not at all). It was a Claude Desktop
rendering bug, reported upstream as
[anthropics/claude-ai-mcp#1069](https://github.com/anthropics/claude-ai-mcp/issues/1069),
with incognito chats as a workaround, and was fixed in Claude Desktop 6.28899.6 (issue
closed). OEC-79 is **not the same cause**: here the host never asks for the view
(`resources/list` and `resources/read` both absent), whereas #76 was about rendering.

**Incognito is not a workaround here.** Incognito chats do not load user-installed plugins:
the browse skill answers "isn't installed in this session", and the plugin's MCP server is
not there either. The #76 workaround relied on the config-file server, which is gone once
only the plugin is installed. With the config entry restored, an incognito chat would still
be a useful test of the config-file server alone (see change 1), but only with plain-language
requests, since plugin skills are unavailable there.

### Hypotheses (to confirm or rule out)

- **A. Double registration.** The model called the tool through the registration the host
  does not render (or the two shadow each other), so the result is shown as text only.
  **Ruled out as the sole cause** by the retest above.
- **B. Host regression in the local-server relay.** `_meta.ui` is dropped for local
  servers (upstream #729), so the host never fetches the view.
- **C. View loaded but not visible** (mounted with zero height, size notifications not
  honoured). Unlikely: the only media requests that day are attributed to a VS Code session,
  and Desktop logged no `resources/read`. Keep it only until change 3 rules it out.
- **D. Conversation type.** The chat was inside a Project (upstream #1180).
- **E. Plugin-bundled servers get no MCP App rendering — CONFIRMED.** Desktop connects its
  chat-window client (`claude-ai`) to extension and config-file servers, not to
  plugin-bundled ones, so the view is never listed or fetched. See "Confirmed" above.
- A, B, C and D are not needed to explain the failure; D (Projects) is still untested.

Intended outcome: we know which hypothesis holds; the gallery shows in a Claude Desktop
chat with the supported install path (the plugin); and Woof's logs are enough to diagnose
this class of failure next time without guessing.

---

## Proposed changes (to spec)

### 1. Reproduce with a single registration

- Remove the manual `claude_desktop_config.json` entry and keep only the plugin, then fully
  quit and relaunch the app. Test in a new chat outside any Project.
- Then the reverse: the manual entry only, with the plugin disabled.
- Record for each case: whether the gallery shows, the client name, and whether
  `resources/list` (at start) and `resources/read` (after `browse_gallery`) appear in
  `woof.log`.
- Config entry restored, in an incognito chat (plugins not loaded there), with a
  plain-language request: isolates the config-file server. Expected if E holds: a client name
  without the `local-agent-mode-plugin:` prefix, `resources/list` and `resources/read`, and
  a visible gallery.
- Run the same call in MCP Inspector or the ext-apps `basic-host` as a control.

### 2. Request-level logging in Woof — done in OEC-75

- Per session client name, version and protocol; per request method, tool name and resource
  URI. The client name already shows whether a request comes through the plugin
  (`local-agent-mode-plugin:` prefix in Claude Desktop), so no separate launch-origin flag
  is needed in `woof-bridge`.

### 3. Gallery view lifecycle beacon

- The gallery posts a small `POST /gallery/{session_id}/log` event when it mounts, when
  `ui/initialize` completes (with the host name and host context it received), and with its
  first measured size. Woof writes these to `woof.log`.
- This tells us whether a view mounted, in which host, and whether it had a non-zero size
  (hypothesis C), without needing host logs.

### 4. Install guidance (with OEC-74)

The plugin alone does not give a gallery in Claude Desktop chat. The alternatives that do
are not good main paths ([OEC-74](74_woofPluginWithMcpServer.md) Finding 0):

- **`.mcpb` desktop extension**: works, but Claude now hides the local install deep in
  Settings › Desktop app › Extensions (or the Developer menu), and the extension directory
  is deprecated in favor of plugins. Not a path to put forward to new users.
- **Config file**: same settings area (Local MCP servers › Edit config), plus hand-written
  JSON; developer-oriented, and admins can disable it.

Proposed:

- Keep the plugin as the main install path (skills + server; works in Cowork and Claude
  Code, and Desktop chat for tool calls).
- State the limitation in the install posts and the plugin README: in Claude Desktop
  **chat**, the gallery does not display with the plugin alone (host limitation, link to
  the upstream report). Point users to Cowork or Claude Code for the gallery, or to the
  `.mcpb` / config file as an advanced fallback.
- If a user installs both the plugin and the `.mcpb`/config server, the tools appear twice;
  document which registration shows the gallery (the non-plugin one) and that this is
  expected until the host is fixed.
- Without the plugin the skills are unavailable and only the tool descriptions guide the
  assistant: check that they are self-sufficient for the browse flow.
- Optional: when bridges from different origins connect to the same instance, log a
  warning.
- To verify: does the gallery render in **Cowork** with the plugin? (The Cowork client may
  differ from Desktop chat; capture the request log.)

### 5. Report upstream — done: [anthropics/claude-ai-mcp#1435](https://github.com/anthropics/claude-ai-mcp/issues/1435)

Follow the issue; once fixed, retest the plugin in Desktop chat and drop the limitation from
the install posts (change 4).

- This is the main fix path, since the alternatives to the plugin are not good install
  paths (change 4). The report includes the request-log excerpts for both installs.
- Not yet in the report (candidate follow-up comment): Desktop spawns two server processes
  for an extension (one per client), so the view talks to a different process than the one
  that ran the tool; this only works for Woof thanks to its shared daemon. Detailed fix
  options: relay the view through the tool's own session (preferred), or connect the
  chat-window client to plugin servers; and in both cases report unrendered views to the
  model, the UI and the log.

### 6. `get_summary` filter guidance (side finding)

- Make the `all`/`any` combination explicit in the `get_summary` and `search_photos`
  argument descriptions, with a short example.

## Test plan

- Done: plugin only (no gallery, only the local-agent-mode client) and `.mcpb` only
  (gallery shows, `claude-ai` + local-agent-mode clients).
- Manual, remaining: plugin in Cowork; plugin and `.mcpb` together; Project chat; incognito
  with the `.mcpb` or config server; each with the request log captured.
- Automated: unit tests for the beacon endpoint (accepts only a valid session, rejects
  oversized payloads). Request logging is covered by OEC-75.
