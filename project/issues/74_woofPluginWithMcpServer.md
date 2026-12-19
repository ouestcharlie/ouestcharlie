# OEC-74: Package Woof as a plugin that bundles the MCP server and the skills, and rewrite the install posts

#status:ongoing

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

## Context

Woof reaches users through three separate artifacts:

- **PyPI wheel** `ouestcharlie-woof`, started with
  `uv tool run --python 3.14 --from ouestcharlie-woof==X.Y.Z woof-bridge`.
- **`.mcpb` bundle** (`manifest.json`, `"type": "uv"`, built by `make` with `mcpb pack`),
  installed through Claude Desktop's Extensions page. This is the path the install posts
  document (`2026-04-01-ouestcharlie-woof-install-first-steps`, `2026-05-13-claude-how-to-step-by-step`)
  and the "Try it today" block (`_includes/tryitnow.md`).
- **Skills-only Claude plugin** `plugins/woof-photo-workflows` in the Woof repo, published
  through the `ouestcharlie` marketplace (`.claude-plugin/marketplace.json`). Its README keeps
  the server out on purpose: *"one documented install path rather than two, and no risk of
  ending up with Woof connected twice."*

A Claude Desktop user installing everything goes through three steps: install the `.mcpb`, add
the marketplace, install the plugin. The skills and the server are versioned separately
(plugin `0.1.0`, server `0.17.0`), although the skills depend on the server's tools.

Anthropic has moved local MCP servers in Claude from Desktop extensions to plugins (Finding 0).
The install posts describe a path that Claude no longer puts forward, with outdated UI paths.

Goal:
1. One plugin that holds both the server and the skills, as the main install path for the
   hosts that can read it. The PyPI command stays the base that every install path wraps.
2. Rewrite the install posts around that plugin, with the `.mcpb` and the config file as
   fallbacks for the cases the plugin doesn't cover.

### Finding 0: state of local MCP servers in Claude (checked 2026-11-23)

From the official docs:

| Topic | What the docs say | Source |
|---|---|---|
| Plugins: plans | Pro, Max, Ultra, Team, Enterprise. Not Free. | [Use plugins in Claude](https://support.claude.com/en/articles/13837440-use-plugins-in-claude) |
| Plugins: surfaces | Web chat, Claude Desktop Chat tab, Cowork; synced to Claude Code (same account, Claude Code ≥ 2.1.273). | same |
| **Local MCP server inside a plugin** | **"A plugin's local MCP server runs in Cowork and Claude Code, not in chat."** Skills do load in chat. | same |
| MCPB directory | "Desktop extension listings in the directory are deprecated, and the directory no longer accepts MCPB submissions." To distribute a local server, put it in a plugin. | [Build a desktop extension with MCPB](https://claude.com/docs/connectors/building/mcpb) |
| Installing a `.mcpb` file | Still supported: double-click, drag onto the window, or Install Extension. No plan restriction stated. Team/Enterprise admins can disable extensions or allowlist them. | same, [Add a connector that isn't in the directory](https://claude.com/docs/connectors/custom/add-unlisted) |
| `claude_desktop_config.json` | Still documented ("Edit Config"). Admins can disable it (`isLocalDevMcpEnabled`). | [Connect to local MCP servers](https://modelcontextprotocol.io/docs/2026-07-28/develop/connect-local-servers), [Configuration reference](https://claude.com/docs/third-party/claude-desktop/configuration) |
| `uv` / Python | Not mentioned. Only Node.js is stated as built into Claude Desktop. | [Local MCP servers on Claude Desktop](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop) |

Observed in Claude Desktop for macOS (Pro plan, 2026-11-23). The support pages lag behind the
app; the blog follows the app:

| Task | Where in the app |
|---|---|
| Plugins page | Left sidebar › **Plugins** (also Settings › Plugins). Filter **All / Connectors / Skills**. Lists plugins, connectors, desktop extensions and config-file servers together. |
| Add a marketplace | Plugins › **Add** › **Add marketplace** (also **Manage marketplaces**). |
| Install a plugin from a file | Plugins › **Add** › **Upload plugin**. |
| Install a `.mcpb` | Settings › **Desktop app** › **Extensions**: drag the `.MCPB` / `.DXT` file onto the page, or **Advanced settings** › Install Extension. Also Developer menu › Extensions › Install Extension… |
| Config-file servers | Settings › Desktop app › Extensions › **Local MCP servers** › **Edit config**. Also Developer menu › Open Developer Config File, then **Reload MCP Configuration**. |
| Server status and logs | Settings › Desktop app › Extensions › Local MCP servers: per server, status (**Running**), command, arguments, **View logs**. Also Developer menu › Open MCP Log File. |
| Labels | `.mcpb` → "Desktop extension" (badge "Custom" on the Extensions page); config file → "Local dev · Local MCP server". |

Still to check:
- How the Developer menu is enabled (probably Help › Troubleshooting › Enable Developer Mode).
  The blog shouldn't depend on it: every step has a Settings path.
- Where a plugin's server appears in the app (Plugins page, Local MCP servers list?) and whether
  it really stays out of the Chat tab, as the docs say.
- ~~Whether **Upload plugin** accepts a zip built from the plugin folder.~~ Yes: it accepts
  `.zip` and `.plugin` files (checked 2026-12-07).

Consequences:
- **Claude Desktop Chat tab and Free plan**: the plugin's server won't run there. These users
  still need the `.mcpb` or the config file.
- **Cowork, paid plans**: the plugin is the one install path, server and skills together.
- **Claude Code** runs the plugin's server too, but has no MCP Apps rendering, so no gallery.
  Not a supported host for Woof (Decision 10).

### Finding 1: MCPB works in Claude Desktop only

| Host | Installs `.mcpb`? | How it installs MCP servers instead |
|---|---|---|
| Claude Desktop | Yes, from Settings › Desktop app › Extensions; the directory is deprecated (Finding 0) | plugins (Cowork, Code), config file |
| Claude Code | Unreliable, not the usual path | `claude mcp add`, `.mcp.json`, plugins |
| VS Code / Copilot | No | `mcp.json`, install links |
| Cursor | No (open feature request) | `mcp.json` |
| Goose, LM Studio | No | config file, `goose://` / `lmstudio://` deeplinks |

The non-Claude rows come partly from third-party blogs. Check the official docs before
publishing a support table on the blog.

### Finding 2: no plugin format is shared by Claude, VS Code and Goose

| | Claude Code / Cowork | VS Code / Copilot | Goose |
|---|---|---|---|
| Agent Skills (`SKILL.md`) | ✅ | ✅ | ✅ (`~/.agents/skills/`, `.agents/skills/`, also `.claude/skills/`) |
| Reads the Claude plugin format (`.claude-plugin/plugin.json`) | ✅ | ✅ detected automatically | ❌ not documented |
| Claude marketplace (`marketplace.json`) | ✅ | ✅ `chat.plugins.marketplaces` (experimental) | ❌ |
| MCP server in the plugin (`.mcp.json`) | ✅ | ✅ including `${CLAUDE_PLUGIN_ROOT}` | ❌ Goose plugins carry skills and hooks only |
| Its own plugin format | Claude | Copilot, Claude, "Agent Plugins 1.0" | Open Plugins (`plugin.json`, `.plugin/`, `.goose-plugin/`), Gemini extensions |

What all of them share is **Agent Skills** and a **stdio MCP server started by a command**.
VS Code reads Claude-format plugins as-is, MCP servers and skills included, once
`chat.plugins.enabled` is on. Goose installs plugins from git
(`goose plugin install <git url>`) into `~/.agents/plugins/<name>/`, but they can't carry an
MCP server.

---

## Changes

### 1. Add the server to the plugin

**File:** `ouestcharlie-woof/plugins/woof-photo-workflows/.mcp.json` (new)

```json
{
  "mcpServers": {
    "ouestcharlie-woof": {
      "command": "uv",
      "args": ["tool", "run", "--python", "3.14", "--from", "ouestcharlie-woof~=0.17.0", "woof-bridge"]
    }
  }
}
```

- Same command as `manifest.json`, so the `.mcpb` and the plugin run the same server.
- `~=X.Y.0` (compatible release), not `==X.Y.Z`: the latest patch release of the current minor
  version (Decision 9). uv resolves the range again at each start, not only on first install:
  checked with uv 0.13.9, a cached `ruff==0.5.0` environment didn't stop `ruff~=0.5.0` from
  running 0.5.7. A new patch release is picked up once uv's cached copy of the PyPI index
  expires.
- Server key `ouestcharlie-woof` to match the name used elsewhere (tool names get the
  `mcp__plugin_<plugin>_<server>__` prefix inside plugins).
- `command: "uv"` needs `uv` on the PATH that Claude Desktop sees (GUI apps on macOS don't read
  the shell profile). Check on a clean machine; fall back to an absolute path in the docs if needed.

### 2. Ship the plugin and the server at the same version

**Files:** `plugins/woof-photo-workflows/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `ouestcharlie/Makefile`

- Plugin version follows the Woof version (`0.17.0`, not `0.1.0`).
- `make bump` also updates: the `version` in `plugin.json` and the plugin entry in
  `marketplace.json`, and the `ouestcharlie-woof~=X.Y.0` specifier in `.mcp.json` and
  `manifest.json` (unchanged by a patch release).
- Fix while there: `server.json` still says `0.13.2` and isn't bumped by `make bump`.

### 3. Plugin metadata and naming

**Files:** `plugin.json`, `marketplace.json`

- Description: no longer "Skills for the Woof photo server, which is installed separately".
- Name stays `woof-photo-workflows` (Decision 6). The blog and READMEs present it as "the Woof
  plugin" and give `woof-photo-workflows` as the name to look for in the marketplace.

### 4. Goose setup (docs only)

- Skills: `goose plugin install <git url>` or copy `plugins/woof-photo-workflows/skills/*` to
  `~/.agents/skills/`.
- Server: add a Goose extension running the same `uv tool run … woof-bridge` command.
- No Goose manifest in the plugin folder for now. If one is added, only at
  `.goose-plugin/plugin.json` (Open decision 1, Risk 4).

### 5. Other hosts (docs only)

- Cursor, LM Studio, VS Code without plugins: JSON snippet with the same command, plus a
  one-click deeplink where the host has one.

### 6. `.mcpb`

- Keep attaching it to releases (built in CI from now on, Change 6c), and keep `site.woof_mcpb_url`.
- Its role changes: no longer the recommended install, but the path for the **Claude Desktop Chat
  tab and the Free plan**, where a plugin's server doesn't run (Finding 0).
- No directory submission (closed).
- Drop it if Claude runs plugin MCP servers in chat, or removes `.mcpb` install.

### 6b. `.plugin` bundle

**File:** `ouestcharlie-woof/Makefile` (done)

- `make plugin` zips `plugins/woof-photo-workflows/` (no `__pycache__`, `.pyc`, `.DS_Store`) into
  `bundles/woof-photo-workflows-X.Y.Z.plugin`, version read from `plugin.json`. `.plugin` is the
  Cowork bundle extension (a zip with `.claude-plugin/plugin.json` at the root).
- Built and attached to the GitHub release by CI, with the `.mcpb` (Change 6c).
- Blog: new `site.woof_plugin_url` next to `site.woof_mcpb_url`, for Plugins › Add › Upload
  plugin.

### 6c. Build the `.mcpb` and the `.plugin` in CI, attach them to the release

**Files:** `ouestcharlie-woof/.github/workflows/_build.yml`, `publish.yml`, `Makefile`

Today the `.mcpb` is built on a dev machine (`make pack`) and uploaded to the GitHub release by
hand; CI builds and publishes only the wheel. Both bundles move to CI so every release carries
them, built from the tagged commit.

`_build.yml` (runs on PRs and on tags), new steps after the wheel build:
- Install the MCPB CLI (`npm install -g @anthropic-ai/mcpb`; Node is already set up for the
  gallery).
- **Version check** (`scripts/check_versions.py`): `pyproject_packaging.toml`, `manifest.json`
  `version`, `server.json`, `plugin.json` and the plugin entry in `marketplace.json` carry the
  same version; on a tag, it is also the tag's version. The commands in `manifest.json` and
  `.mcp.json` take `ouestcharlie-woof~=X.Y.0` for that version. Fail otherwise. Catches a missed `make bump` before anything is published.
- `mcpb validate manifest.json`, then `make pack plugin`, which write to `bundles/` (not
  `dist/`: the publish job uploads `dist/` to PyPI as is, like `deps-dist/` today). Done in the
  Makefile, with `bundles/` in `.gitignore` and `.mcpbignore`, so local and CI builds share one
  recipe.
- Upload `bundles/` as a `bundles` artifact. On PRs this checks that both bundles still build;
  reviewers can download them to test an install.

`publish.yml`, new job `release` after `publish`:
- `needs: publish`: the bundles run `ouestcharlie-woof~=X.Y.0`, so on a new minor version they
  can't install anything before `X.Y.0` is on PyPI. Attaching them after the publish keeps
  every release installable.
- `permissions: contents: write`, downloads the `bundles` artifact, then
  `gh release create "$GITHUB_REF_NAME" --verify-tag --generate-notes bundles/*`, or
  `gh release upload --clobber` when the release already exists (drafted by hand with notes).
- Asset names stay `ouestcharlie-woof-X.Y.Z.mcpb` and `woof-photo-workflows-X.Y.Z.plugin`: the
  blog's `site.woof_mcpb_url` / `site.woof_plugin_url` follow the same pattern.

`README_DEV.md`: release steps become `make bump`, commit, tag `vX.Y.Z`, push the tag; no manual
upload. `make pack plugin` stays for local tests.

### 7. Woof repo documentation

| File | Change |
|---|---|
| Woof `README.md` | Install section: per-host table (plugin for Claude Cowork / Code and VS Code, `.mcpb` or config file for the Claude Desktop Chat tab, manual for Goose and others). `uv` as a prerequisite. |
| `plugins/woof-photo-workflows/README.md` | Remove "Install Woof first" and the rationale for leaving the server out. Add: remove the `.mcpb` extension when switching to the plugin. Requirements table: Woof is included; `uv` required; paid Claude plan. |
| Woof `README_DEV.md` | How to test the plugin locally (VS Code `chat.pluginLocations`, Claude Desktop Upload plugin). |
| `design/HLD.md` | Distribution section, if any: PyPI as the base, plugin and `.mcpb` as wrappers. |

### 8. Blog rewrite (`ouestcharlie.github.io`)

Keep both post slugs: four posts link to them with `post_url`. Update `last_modified_at`.

**`2026-05-13-claude-how-to-step-by-step.md`**: full rewrite, new screenshots.

1. Prerequisites: Claude Desktop; `uv` installed (no longer "bundled with Claude Desktop", the
   docs don't say so); macOS `brew install inih brotli gettext`. Which path for which plan and tab:

   | You use | Plan | Install |
   |---|---|---|
   | Cowork | Pro and above | A. Plugin (server + skills) |
   | Chat tab | any, Free included | B. `.mcpb` desktop extension |
   | Anything, if A or B fails | any | C. Config file |

2. **A. Plugin**: Plugins › Add › Add marketplace › `ouestcharlie/ouestcharlie-woof` › install
   the Woof plugin. Alternative: download the `.plugin` from releases, Plugins › Add › Upload
   plugin (no marketplace, but no automatic updates either).
3. **B. `.mcpb`**: download from releases; Settings › Desktop app › Extensions; drag the file
   onto the page, or Advanced settings › Install Extension. Skills: optional, via A's marketplace
   (skills load in chat).
4. **C. Config file**: Settings › Desktop app › Extensions › Local MCP servers › Edit config,
   `mcpServers` snippet, restart (or Developer menu › Reload MCP Configuration).
5. **Check**: Plugins page (Connectors filter) lists Woof **once**. Two entries (e.g.
   "Desktop extension" and "Local dev") means two copies: remove one. Settings › Desktop app ›
   Extensions › Local MCP servers shows **Running**.
6. **Upgrading from the `.mcpb`**: remove the extension before installing the plugin.
7. First steps (library, index, search): keep, refresh screenshots if the UI changed.
8. Troubleshooting: logs from Local MCP servers › View logs; uv not found; Enterprise admin
   policies that block extensions or local servers.

**`2026-04-01-ouestcharlie-woof-install-first-steps.md`**

- Option A becomes the plugin (Claude Cowork / Code, VS Code). Claude Desktop Chat tab: point to
  the step-by-step post. Option B: manual `uvx` (Goose, Cursor, others).
- Merge "Install skill plugin (optional)" into Option A. Keep an anchor with the same id, or
  update the links in `2026-08-26-…`, `2026-08-27-…`, `2026-10-20-darktable-and-woof`.
- Fix the Claude Desktop plugin UI path (now Plugins › Add › Add marketplace).

**Other pages**

| File | Change |
|---|---|
| `_includes/tryitnow.md` | Step 1 "single double-click" on the `.mcpb` → plugin first, `.mcpb` for chat. |
| `2026-07-31-personal-photo-gallery-Claude-Strava-OuEstCharlie-Woof.md` line 71 | "installed … via a small package bundle" → "installed as a plugin". |
| `2026-08-27-ai-workflow-sort-photos-using-strava-activity-log.md` | Prerequisites point to the step-by-step post only; check the wording after the rewrite. |

Command in the snippets: the plugin and the `.mcpb` take `ouestcharlie-woof~=X.Y.0`; the manual snippets use
`uvx --from ouestcharlie-woof` unpinned, which can keep a stale cached version. Use
`ouestcharlie-woof@latest` or say how to upgrade.

---

## Implementation status (2026-12-07)

Done, not committed:
- Woof repo: plugin `.mcp.json`; plugin, marketplace and `server.json` at `0.17.0`; new plugin
  description; `make pack plugin` into `bundles/`; `scripts/check_versions.py`; CI builds both
  bundles (`_build.yml`) and attaches them to the release after the PyPI publish
  (`publish.yml`); README install table, plugin README, README_DEV (plugin testing, releasing).
- ouestcharlie repo: `make bump` (010) also updates `server.json` (package version only, not the
  registry entry's own `version`), `plugin.json`, the marketplace entry, and writes
  `ouestcharlie-woof~=X.Y.0` in `.mcp.json` and `manifest.json`; HLD repository table.
- Server command: `~=X.Y.0` instead of `==X.Y.Z` in `.mcp.json` and `manifest.json`
  (2026-12-10), version check and docs adapted.
- Blog: step-by-step post rewritten (A plugin / B `.mcpb` / C config file, check-once,
  troubleshooting); first-steps post (Option A plugin, skills section merged with its anchor
  kept, `@latest` in snippets, Goose skills); `tryitnow.md`; 07-31, 08-26, 08-27, 10-20 wording;
  `site.woof_plugin_url`. Local Jekyll build passes, anchors resolve.

Left:
- Screenshots: seven `<!-- TODO screenshot -->` markers in the step-by-step post (HTML
  comments, not visible on the page).
- `site.woof_plugin_url` points at `v0.17.0/woof-photo-workflows-0.17.0.plugin`, which isn't on
  the v0.17.0 release: upload `bundles/woof-photo-workflows-0.17.0.plugin` there by hand (it
  runs 0.17.0, already on PyPI), or publish the blog after the next release and point the URL
  at it.
- VS Code: the posts and READMEs now use **Chat: Manage Plugin Marketplace** › **Add
  Marketplace** › `ouestcharlie/ouestcharlie-woof` (2026-12-10: VS Code accepts the repo as a
  marketplace, listed under User). **Chat: Install Plugin from Source** expects a repo that is
  one plugin, so it was dropped. Clicking the marketplace opens **Browse** filtered on it, with
  woof-photo-workflows and an **Install** button (checked 2026-12-10, still the published
  skills-only plugin). Still to check once the new plugin is pushed: the install works, the Woof
  server starts from `.mcp.json`, the skills appear.
- All of Verification (installs in Cowork, Chat tab, VS Code, Goose; clean-machine
  first launch; first CI run of the bundle steps).
- The Finding 0 checks still open (Developer menu, where a plugin's server appears).

## Decisions

1. **PyPI is the base.** Every install path runs the same `uv tool run … woof-bridge` command.
2. **One plugin for Claude and VS Code**, in the Claude format, with the server and the skills.
3. **Plugin version = Woof version**, bumped together. The server command takes any patch
   release of that minor version (Decision 9).
4. **Plugin is the main Claude path**; `.mcpb` stays for the Chat tab and Free plan; config file
   as last resort.
5. **No skills-only variant.** The `.mcpb` users who want skills install the same plugin; see
   Risk 1.
6. **Plugin name stays `woof-photo-workflows`.** More distinctive than `woof` in a marketplace
   or plugin list, and existing installs keep working. Can be revisited later; a rename then
   breaks existing installs and changes the tool prefix (`mcp__plugin_<plugin>_…`).
7. **`.plugin` file on each release**, for Upload plugin (Change 6b).
8. **CI builds and attaches the release bundles** (`.mcpb`, `.plugin`), after the PyPI publish
   (Change 6c). No more manual uploads.
9. **Server command takes `ouestcharlie-woof~=X.Y.0`**, in `.mcp.json` and `manifest.json`:
   patch releases reach existing installs without a new plugin or `.mcpb`. A new minor version
   needs `make bump` and a new plugin / `.mcpb`, as before.
10. **Claude Code is not a supported host.** It has no MCP Apps rendering, so Woof's gallery
    doesn't show; tools and skills alone miss the point. Not documented for users; VS Code is
    the test host for the plugin (`chat.pluginLocations`).

## Open decisions

1. **Goose manifest.** Add an Open Plugins manifest so `goose plugin install` works, or only
   document copying the skills. If added, it goes at `.goose-plugin/plugin.json` only, never a
   root `plugin.json` or `.plugin/plugin.json`, which VS Code also reads (Risk 4). Decide after
   checking that Goose reads `.goose-plugin/` and that VS Code ignores it (Verification).

## Risks

1. **Woof connected twice.** Seen on a dev machine: "OuEstCharlie Woof (Desktop extension)" and
   "woof (Local dev)" both active. With the server in the plugin, a `.mcpb` user who adds the
   plugin for the skills gets a third copy in Cowork. Mitigation: one documented path per
   surface, a "check Woof is listed once" step in the post. Consider a warning from
   `woof-bridge` at startup if it can detect another instance.
   Open: a Chat-tab user who wants the skills needs the plugin, which also brings the server
   into Cowork. Check what this does when both are used.
2. **`uv` required.** A plugin can't install `uv`, and GUI apps may not see it on PATH. The
   first launch downloads Python 3.14 and the wheel; check it finishes within each host's MCP
   startup timeout.
3. **Claude Desktop Chat tab.** Answered by the docs: plugin servers don't run there (Finding 0).
   Confirm in the app.
4. **Two manifests in one folder.** VS Code recognises three manifest paths
   ([plugin reference](https://code.visualstudio.com/docs/agents/reference/agent-plugin-reference),
   "Plugin formats"): a root `plugin.json` (Agent Plugins 1.0 if it declares that `$schema`,
   otherwise Copilot, the default), `.claude-plugin/plugin.json` (Claude) and
   `.plugin/plugin.json` (legacy OpenPlugin). It "auto-detects the plugin format by checking the
   root manifest and format-specific manifest paths"; the docs don't say whether, with several
   present, it picks one or loads them all. A Claude Code / Copilot sample repo reports duplicate
   agents when the Copilot extension merged two `plugin.json` files.
   Consequences of a Goose manifest, by path:
   - Root `plugin.json` or `.plugin/plugin.json`: VS Code reads it next to the Claude manifest.
     The skills may load twice; or the other format wins, `.mcp.json` is ignored and the server
     doesn't start.
   - `.goose-plugin/plugin.json`: not a path VS Code lists, so no interference expected. Whether
     Goose reads it comes from third-party sources (Finding 2): to confirm.
   Mitigation: no Goose manifest outside `.goose-plugin/`; test VS Code with it present.
5. **Tool name prefix.** The skills don't hard-code `mcp__…` tool names today. Keep it that way.
6. **Claude UI keeps moving.** The support pages already lag behind the app. Date the
   screenshots in the post ("Claude Desktop for macOS, November 2026").

---

## Verification

- (FAIL) Cowork (Claude Desktop): Plugins › Add › Add marketplace, install the plugin, Woof tools work
  in a Cowork task. Note where the server appears (Plugins page, Local MCP servers).
  Open issue: https://github.com/ouestcharlie/ouestcharlie-woof/issues/97
- Claude Desktop Chat tab: confirm the plugin's server is not available; the `.mcpb` works.
- (DONE) VS Code: with `chat.plugins.enabled` and the marketplace in `chat.plugins.marketplaces`, the
  plugin installs, the server starts and the skills appear in Configure Skills.
- Goose: skills load after the documented setup; the extension starts Woof.
- If a Goose manifest is added (Open decision 1): `goose plugin install <git url>` finds
  `.goose-plugin/plugin.json` and the skills load; VS Code with that file present lists the
  plugin once, each skill once, and the Woof server starts.
- (DONE) `make bump VERSION=…` updates `pyproject.toml`, `manifest.json`, `server.json`, `.mcp.json`,
  `plugin.json` and `marketplace.json`.
- CI, on a PR: the `bundles` artifact holds both files; a version mismatch (e.g. `plugin.json`
  edited by hand) fails the build.
- (DONE) CI, on a tag: after the PyPI publish, the GitHub release has `ouestcharlie-woof-X.Y.Z.mcpb` and
  `woof-photo-workflows-X.Y.Z.plugin`; both install (Settings › Extensions, Plugins › Upload
  plugin).
- (DONE) First launch on a clean machine (no `uv` cache, no Python 3.14) finishes without a startup timeout.
- (DONE) Blog: local Jekyll build passes; every `post_url` link and the `#install-skill-plugin-optional`
  links resolve; the step-by-step post followed on a clean machine reaches a first search.

## References

- [Use plugins in Claude](https://support.claude.com/en/articles/13837440-use-plugins-in-claude)
- [Build a desktop extension with MCPB](https://claude.com/docs/connectors/building/mcpb)
- [Add a connector that isn't in the directory](https://claude.com/docs/connectors/custom/add-unlisted)
- [Getting Started with Local MCP Servers on Claude Desktop](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop)
- [Claude Desktop configuration reference](https://claude.com/docs/third-party/claude-desktop/configuration)
- [Connect to local MCP servers (MCP docs)](https://modelcontextprotocol.io/docs/2026-07-28/develop/connect-local-servers)
- [Agent plugins in VS Code](https://code.visualstudio.com/docs/agent-customization/agent-plugins)
- [VS Code agent plugin authoring reference](https://code.visualstudio.com/docs/agents/reference/agent-plugin-reference)
- [Goose – Agent Skills](https://goose-docs.ai/docs/guides/context-engineering/using-skills/)
- [Goose – Plugins](https://goose-docs.ai/docs/guides/context-engineering/plugins)
- [Plugin marketplace shared between Claude Code and Copilot (sample)](https://github.com/tinestaric/plugin-marketplace-sample)
- [Which AI tools support MCP well (May 2026)](https://www.mcpbundles.com/blog/state-of-mcp-clients)
- [Cursor forum – Add MCPB support](https://forum.cursor.com/t/add-mcpb-support-for-easy-mcp-server-installation/136168)
- [Azure MCP Server as MCPB](https://devblogs.microsoft.com/azure-sdk/azure-mcp-server-mcpb-support/)
