# OEC-74b: A skill to search the library and show the results in the gallery

#status:done

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

## Context

Since [OEC-74](74_woofPluginWithMcpServer.md), Woof ships as the plugin `woof-photo-workflows`:
the MCP server plus two skills, both about sorting:

- `sort-enrich-photos-interactive-clusters`: file a camera roll into per-event folders.
- `sort-enrich-photos-strava`: match photos to Strava activities.

Woof's main use, though, is plain search and display: "show me my photos from the Alps in July",
"photos taken with the Nikon in 2024". No skill covers that. Tested with 0.18.0 in Cowork: to
get Claude to search and open the gallery, the request has to go through one of the sorting
skills. Without a skill, Claude doesn't reliably pick Woof's tools, and when it does it tends
to list results as text instead of calling `browse_gallery`.

The sorting skills already know the sequence (search, then display: "searching and displaying
are separate operations"), but bury it in a sorting workflow, behind a description that only
triggers on sort/tidy/tag requests.

Goal: a third skill, read-only, that triggers on any request to find, show or browse photos and
always ends with the gallery open.

---

## Changes

### 1. New skill `browse-photos`

**File:** `ouestcharlie-woof/plugins/woof-photo-workflows/skills/browse-photos/SKILL.md` (new,
no `scripts/`)

Frontmatter `description` (drives triggering, so it lists the phrasings):

> Search a photo library and show the matching photos and videos in the Woof gallery. Use this
> whenever someone asks to see, show, find, browse, look at or pull up photos or videos; when
> they describe photos by date, place, trip, camera, lens, person, tag, rating or file type;
> when they ask how many photos match something; and when they ask to open or reopen the
> gallery. Read-only: nothing is moved or rewritten. For sorting, tagging or captioning, use
> the sort-enrich-photos skills.

Body, short (the tool docstrings already document the filter syntax; the skill must not copy it):

1. **Pick the library.** `list_libraries`. One library: use it. Several: use the one the person
   named, otherwise ask. None: say how to register one (`register_library`) and stop.
2. **Learn the fields before filtering.** `list_search_fields` for the library: field names,
   types and filter formats. The values in use (tags, cameras, date range) come from
   `get_summary` without a filter, not from `list_search_fields`. Map the request onto real values, with the
   existing spelling (`Holiday`, not `Holidays`; `Places|France|Savoie` for "Savoie").
3. **Size it when unsure.** `get_summary` with the same filters, to check the request isn't
   empty or the whole library. Empty: loosen (wider dates, ancestor tag, full text) and say
   what was changed. Don't open an empty gallery.
4. **Search.** `search_photos`, one call per distinct query. An "or" across different fields
   (e.g. "the Nikon shots, and anything tagged Alps") can be one `any` group or two calls;
   two calls are fine since the gallery merges them.
5. **Show.** `browse_gallery` with every `session_id` from step 4 and a short `query_summary`
   in the person's words ("Alps, July 2026"). This step is the point of the skill: never end on
   search results alone, never list photos as text instead.
6. **Reply.** One or two lines: what was searched (filters in plain words), how many matched,
   and any loosening from step 3. The gallery shows the photos; the reply doesn't repeat them.

Follow-up requests ("only the ones with GPS", "add August") repeat 4–5 with the new filters
and open a new gallery; they don't refer to the old one as if it had changed.

Rules carried over from the other skills:
- No hard-coded `mcp__…` tool names (OEC-74 Risk 5): use the bare tool names.
- Dates: full timestamps on both bounds when an exact range is known (the filter doc's own
  example); year or month strings otherwise.
- Paths: library-relative, as the tools return them.

### 2. Point the sorting skills to it

**Files:** both `sort-enrich-photos-*/SKILL.md`

One line near the top of each, next to the existing cross-reference: "To only look at photos,
use `browse-photos`." Their descriptions stay as they are, so a "show me" request doesn't
trigger a sorting skill.

### 3. Plugin metadata and docs: "three skills"

| File | Change |
|---|---|
| `plugins/woof-photo-workflows/.claude-plugin/plugin.json` | Description: browsing first, then sorting. |
| `.claude-plugin/marketplace.json` | Plugin entry description: "two skills" → browse + two sorting skills. |
| `plugins/woof-photo-workflows/README.md` | Line 8 "two skills"; the skills section (line 110) gets a `browse-photos` entry first, with two example requests. |
| Blog `2026-04-01-ouestcharlie-woof-install-first-steps.md` line 15 | "two skills" → three, browse first. |
| Blog first-steps section (search, display) | Mention that asking "show me…" uses the skill; no change to the steps. |

### 4. Release

Goes out with the next Woof version (plugin and server share it, OEC-74 Decision 3). No server
change, so a patch release is enough; but a patch only reaches existing installs for the server
(`~=X.Y.0`), not for the plugin's skills: those need the plugin to be updated from the
marketplace. Say so in the release notes.

---

## Decisions

1. **One read-only skill**, separate from the sorting skills. Keeps its description narrow
   enough not to trigger on sorting requests, and the sorting skills' descriptions narrow
   enough not to trigger on "show me".
2. **No scripts.** Every step is a tool call; nothing to compute locally.
3. **Always end with `browse_gallery`.** A text list is the failure mode the skill exists to
   prevent.
4. **Filter syntax stays in the tool docstrings**, not repeated in the skill, so it can't drift.

5. **Name `browse-photos`**: short, matches the tool `browse_gallery`. The sorting skills use
   `verb-object-method`; a browse skill has no method.
6. **Indexing**: the skill offers `index_library` only when `get_summary` without a filter
   returns nothing for the library; it never starts indexing unasked.
7. **Count questions** ("how many…") are answered from `get_summary`'s `mediaCount`, then the
   gallery is shown as usual (Decision 3).

## Implementation status (2026-12-11)

Done, not committed:
- `skills/browse-photos/SKILL.md` (steps 1–6, follow-ups).
- Cross-reference line in both sorting skills.
- `plugin.json` and `marketplace.json` descriptions; plugin README (three skills,
  `browse-photos` section first, browse example in "Start here").
- Blog first-steps post: "three skills" (line 15) and a sentence under "3. Start browsing".
- `pytest tests/test_skill_scripts.py` passes; `make plugin` bundle contains the skill.

Left: Verification (needs a host that renders the gallery), release notes (Change 4).

## Risks

1. **Overlap with the sorting skills.** "Show me the unsorted photos" could match both.
   Mitigation: the interactive-clusters description already claims "which photos are still
   unsorted"; `browse-photos` claims viewing only. Test both phrasings (Verification).
2. **Gallery not rendered in Cowork with the plugin** (Context). The skill can be right and
   still show nothing there; don't read that as a skill failure.

---

## Verification

In VS Code with the plugin loaded from `chat.pluginLocations` (and in Cowork once the gallery
renders there), in a new conversation each:

- "Show me my photos from July 2026" → skill triggers, `list_search_fields`, `search_photos`,
  `browse_gallery`; gallery opens with the right count; reply is short.
- "Photos taken with the Nikon or tagged Alps" → one gallery, merged, no duplicates.
- "Photos from Atlantis" (no match) → loosens or says nothing matched; no empty gallery.
- Two libraries registered, none named → asks which one.
- "Sort this camera roll" → a sorting skill triggers, not `browse-photos`.
- "Which photos are still unsorted?" → interactive-clusters skill, not `browse-photos`.
- Plugin bundle (`make plugin`) contains `skills/browse-photos/SKILL.md`; `pytest
  tests/test_skill_scripts.py` still passes (it globs `*/scripts/`, so a skill without scripts
  is fine).
