# OEC-74c: An icon for the plugin and the MCP server

#status:ongoing

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

## Context

Since [OEC-74](74_woofPluginWithMcpServer.md), Woof ships as the plugin `woof-photo-workflows`
(MCP server + skills). Only the `.mcpb` bundle has an icon today: `manifest.json` sets
`"icon": "icon.png"` (the Woof dog, 512×512, 257 KB, in `ouestcharlie-woof/`). The plugin, the
MCP server's handshake and the MCP registry entry have none, so clients show a generic icon.

Three separate places can carry an icon, each reaching a different surface:

| Where | Field | Seen by |
|---|---|---|
| `plugin.json` | `icon` (path inside the plugin, `./…`) | Anthropic's plugin directory only; Claude Code ignores it |
| MCP `serverInfo` (`initialize` result) | `icons: Icon[]` (https or `data:` URI) | Any MCP client that renders server icons |
| `server.json` (MCP registry) | `icons: Icon[]` (https only, ≤255 chars) | Registry listings |

`marketplace.json` has no icon field: `claude plugin validate` reports `icon` in a marketplace
entry as an unknown field.

The plugin starts `woof-bridge`, which relays JSON-RPC between stdio and Woof's `/mcp` endpoint
unmodified, so the `serverInfo` icons are set once in Woof's server, not in the bridge.

Goal: show the Woof icon wherever the plugin or the server is listed or connected.

---

## Changes

### 1. MCP server icon (`serverInfo`)

The only change that reaches users who installed through our marketplace.

**Files:** `ouestcharlie-woof/src/woof/icon-96.png` (new), `ouestcharlie-woof/src/woof/mcp_server.py`

- Add a 96×96 copy of `icon.png` (~17 KB) as package data:
  `sips -z 96 96 icon.png --out src/woof/icon-96.png`.
- Pass it to FastMCP (supports `icons=` since 2.13; we pin `fastmcp>=3.2`), embedded as a
  `data:` URI so it works offline and makes no external request, consistent with the privacy
  stance:

```python
import base64
from importlib.resources import files
from mcp.types import Icon

_ICON = base64.b64encode((files("woof") / "icon-96.png").read_bytes()).decode()

self.mcp = FastMCP(
    "ouestcharlie-woof",
    icons=[Icon(src=f"data:image/png;base64,{_ICON}", mime_type="image/png", sizes=["96x96"])],
)
```

- Check the PNG is included in the built wheel (both `pyproject.toml` and
  `pyproject_packaging.toml`).
- Takes effect for users after a PyPI release and a Woof restart. Each client decides whether
  to render server icons.

### 2. Plugin icon

**Files:** `ouestcharlie-woof/plugins/woof-photo-workflows/icon.png` (new),
`ouestcharlie-woof/plugins/woof-photo-workflows/.claude-plugin/plugin.json`

- Copy `icon.png` into the plugin folder (the path must stay inside the plugin root).
- Add `"icon": "./icon.png"` to `plugin.json`.
- Only useful for a submission to Anthropic's plugin directory; no visible change in Claude
  Code or the marketplace.

### 3. MCP registry icon

**File:** `ouestcharlie-woof/server.json`

Add at the top level (registry schema requires an https URL):

```json
"icons": [
  {
    "src": "https://raw.githubusercontent.com/ouestcharlie/ouestcharlie-woof/HEAD/icon.png",
    "mimeType": "image/png",
    "sizes": ["512x512"]
  }
]
```

---

## Testing

- Unit: the `initialize` result's `serverInfo.icons[0]` is a `data:image/png;base64,` URI that
  decodes to a 96×96 PNG.
- `claude plugin validate` passes on the plugin and the marketplace.
- `server.json` validates against the registry schema.
- Manual: connect from Claude Desktop/Cowork, VS Code and Goose; note which ones render the icon.

## Open questions

- Also provide a dark-theme variant (`theme: "dark"`)? Check how the current icon looks on a
  dark background first.
- "Photo icon" read as the existing Woof logo; a camera/picture glyph would only swap the PNG.
