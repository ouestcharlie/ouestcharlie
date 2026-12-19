# OEC-80: Leaner, self-contained search tool descriptions, shared by Woof and Wally; aspectRatio search field

#status:ongoing

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

## Implementation notes

Implemented on branch `feature/oec-80_leanerSearchToolDescriptions` (monorepo and
ouestcharlie-woof). Differences from the spec below, found while implementing:

- **FastMCP drops `Returns:`.** FastMCP 4 keeps only the docstring text before its first
  section as the tool description, turns `Args:` into parameter descriptions, and
  discards `Returns:`. No Returns text ever reached the model. Result information
  (`session_id` to pass on, `totalCount`, the per-library list of `get_summary`, …) is
  now written in the description itself.
- **One shared text per parameter.** `tool_docs.py` exposes `FILTERS_DOC`,
  `FULL_TEXT_FILTER_DOC`, `SORT_BY_DOC` and `SORT_ORDER_DOC`. Woof places each in its own
  `Args:` entry, indented so the parser attaches it to the right parameter (a single
  multi-parameter block broke the parsing and sent the whole docstring as the
  description). `FILTER_SYNTAX_DOC` / `SORT_SYNTAX_DOC` remain the complete entries
  Wally embeds.
- **Woof's `get_summary` refers to `search_photos`** for the filter syntax instead of
  repeating the field list. The model sees both descriptions, and this halves the cost
  of the shared text.
- **Size measured on the full `tools/list` payload** (descriptions and input schemas,
  since `Args:` text moves into the schemas): 14,518 → 7,538 bytes. The Woof test caps
  it at 8,000.
- **Lazy toolkit shortcuts.** Importing `wally.tool_docs` from Woof first loaded
  LanceDB, PyArrow and the MCP server stack through the toolkit's top-level `__init__`
  (+0.44 s, +84 MB in the daemon). The top-level shortcuts are now resolved on first
  access (PEP 562), so importing `ouestcharlie_toolkit.model` costs 3 ms and no extra
  memory. A toolkit architecture test guards it.
- **`get_summary` always returns a list** of `{"name", "summary"}`, one entry per library:
  with `library_name`, a list of one (it used to return the bare summary). The MCP
  Inspector flagged the former `list[Any] | dict` return type: `list[Any]` produced an
  empty `"items": {}` schema, which some clients refuse. Entries are typed
  (`LibrarySummary`), and a Woof test rejects any empty subschema in tool input or output
  schemas. Wally's own `get_summary` (one library, called by Woof) is unchanged.
- **Tag rules live in `FILTERS_DOC`, not in a field hint.** D1 gives `tags` the hint
  `"|"-separated path, case-insensitive`; the field has no hint, and the path and case
  rules are written once in `FILTERS_DOC`, next to the other filter rules.
- **Full-text columns are listed in `FULL_TEXT_FILTER_DOC`**, the `full_text_filter`
  parameter's own text, rather than in `FIELDS_DOC`.
- **Release:** Woof now imports `wally.tool_docs`, which doesn't exist in released Wally
  0.18.x. Release Wally and the toolkit with this change before Woof, and raise Woof's
  `ouestcharlie-wally` floor to that version.
- **Website posts** (§9): edited in `ouestcharlie.github.io` on its ongoing
  `feature/OEC-74_plugin` branch (no separate OEC-80 branch). "*list search fields*" became
  "*get summary*". The screenshot `012.png` doesn't show the removed tool.

## Context

A simple "show me the photos from …" request can take about a minute in Claude. Part of
that is turns: until recently the `browse-photos` skill went through `list_libraries` →
`list_search_fields` → `get_summary` → `get_summary` → `search_photos` → `browse_gallery`.
The skill has been reduced to `list_libraries` (or `get_summary` when the right tags are
unclear) → `search_photos` → `browse_gallery`. The tool descriptions still work against
this:

1. **They are heavy.** The Woof MCP tools take about 13 KB of description, and the host
   sends it with every request. `get_summary` (about 3.8 KB) and `search_photos` (about
   3.0 KB) each embed the same 1.9 KB filter-syntax block, and `get_summary` also describes
   the exact shape of each statistic it returns.
2. **They add an extra call, for information that never changes.** `search_photos` and
   `get_summary` say "use `list_search_fields` … before constructing a query", and three
   Wally errors send the model there too. But the answer is the same for every library,
   because it comes only from `PHOTO_FIELDS` and `_FIELD_FORMAT`. Woof's
   `_get_fields_raw` has no other user: the gallery and the skills don't use it. The
   `list_search_fields` docstring is also out of date: its list of types has no TEXT,
   FLOAT_RANGE or BOOL.
3. **They don't say everything the model needs.** Once `list_search_fields` is gone, the
   descriptions have to give the field names, the value format per type, which fields can
   be sorted, the full-text columns, the values for fields with a closed set
   (`mediaType`), and units (`exposureTime` in seconds, `focalLength` in mm).
5. **Portrait vs landscape can't be searched.** `orientation` is the raw EXIF tag, and
   `width`/`height` are stored before rotation, so neither field (nor any filter, which
   can't compare two fields) answers "portrait photos".
4. **There are two copies.** Woof (`ouestcharlie-woof/src/woof/mcp_server.py`) keeps its
   own `_FILTER_SYNTAX_DOC` / `_SORT_SYNTAX_DOC`. A comment says it is "kept textually
   identical" to Wally's (`packages/wally/src/wally/agent.py`), but no test checks this.
   Woof already depends on `ouestcharlie-wally`, so it can import the text.

Server-level MCP `instructions` were considered and rejected. Claude Code reads them, but
Claude Desktop reportedly ignores them, and the filter syntax is needed to use the tools at
all. Everything stays in the tool descriptions.

Goal:
- `list_search_fields` is removed from both Wally and Woof;
- `search_photos` and `get_summary` describe their whole input, generated from
  `PHOTO_FIELDS`, and Woof imports that text from Wally;
- errors are enough to correct a query without another call;
- per-field hints (allowed values, units) come from `FieldDef.hint` (decision D1);
- a derived `aspectRatio` field replaces `orientation` as a search field (decision D2);
- total description size goes from about 13 KB to about 7 KB.

---

## Decisions

### D1. Per-field hints: repurpose `FieldDef.label` as `FieldDef.hint`

**Decision:** rename `FieldDef.label` to `hint`. It holds the short text the tool
description shows after the field name: allowed values (`photo|video`) or a unit
(`seconds`, `mm`, `f-number`). `FIELDS_DOC` is built from it.

**Rationale:**
- Some fields need a field-specific hint besides their type's format. `mediaType`
  accepts only `photo|video`. `exposureTime` and `durationSeconds` are in seconds,
  `focalLength` in mm, `aperture` is an f-number. Without these, "videos", "shutter
  slower than 1/30" or "shot at 50 mm" get mapped wrongly.
- `label` already holds most of these units ("Exposure time (s)", "Focal length (mm)").
  Its only reader is `list_search_fields`, which this issue removes. Reusing it keeps one
  attribute instead of leaving a dead one next to a new one.
- The hints stay in `PHOTO_FIELDS`, next to the field they describe, so a rename or a new
  field updates the descriptions without a second list to keep in sync.

**Options not chosen:**

| Option | Why not |
|---|---|
| A. A new `FieldDef.values` attribute | Adds an attribute for one field. It doesn't cover units, and it leaves `label` with no reader. It can still be added later if `mediaType` values need checking with a clear error. |
| B. Hard-coded notes in `tool_docs.py` | A second list to keep in sync with `PHOTO_FIELDS`. A renamed field leaves a stale key. |
| D. Nothing; the model reads `get_summary` facets | Puts back the extra call this issue removes, and units stay unstated. |

**Trade-off accepted:** the hint is free text, so allowed values aren't checked.

### D2. Replace `orientation` with a derived `aspectRatio` search field

**Decision:**
- Add a FLOAT_RANGE search field `aspectRatio`: displayed width ÷ height, computed at
  index time from `width`, `height` and `orientation`. Its hint is `"displayed width ÷
  height; <1 portrait, >1 landscape"`.
- Keep `orientation` in the index (the previews and thumbnails need it to show photos
  upright), but remove it from the search fields.

**Rationale:**
- Today no query can find portrait or landscape photos:
  - `orientation` is the raw EXIF tag (1–8). Values 5–8 mean the image is shown rotated
    90°, which swaps width and height.
  - For photos, `width`/`height` come from `PixelXDimension`/`PixelYDimension`, the
    stored size **before rotation**. A phone portrait shot is usually stored landscape
    with orientation 6, so `width > height`.
  - The filter grammar can't compare two fields, so `width < height` can't be written
    either.
- A single number covers every shape question with a range: portrait `{max: 0.95}`,
  landscape `{min: 1.05}`, square around 1, panorama `{min: 2}`. It can also be sorted.
- Keeping the raw `orientation` searchable would cost space in the description and invite
  queries that return the wrong photos.

**Options not chosen:**

| Option | Why not |
|---|---|
| A. Keep `orientation` searchable with a hint | Still can't answer "portrait" correctly. |
| B. Only hide `orientation` | Removes the misleading field but leaves the question unanswerable. |
| A `landscape\|portrait\|square` string field | Thresholds fixed at index time, and no panoramas. The float covers all of these with a range. |

**Trade-off accepted:** this issue now touches the index schema (a new column). The
migration fills the column for existing photos in place (§7), so no reindex is needed.

---

## Changes

### 1. Shared tool docs, generated from the field config (Wally)

**File:** `packages/wally/src/wally/tool_docs.py` (new). Move the doc constants and
`_FIELD_FORMAT` out of `agent.py`.

- **`FIELD_FORMAT`**: a short value format for each `FieldType` used by `PHOTO_FIELDS`
  (`DESCRIPTIVE` has no field and no format). Shorten the current texts, for example:

  | Type | Format |
  |---|---|
  | DATE_RANGE | `{min, max}` ISO, partial ok: `"2024"`, `"2024-07"`, `"2024-07-14T18:30"` |
  | INT_RANGE / FLOAT_RANGE | `{min, max}`, either optional |
  | STRING_MATCH | `"text"` (substring, case-insensitive) or `{value, mode: startswith\|contains\|exact}` |
  | STRING_COLLECTION | `["a", "b"]`, all must match |
  | BOOL | `true` / `false`; items with no value are excluded |
  | GPS_BOX | `{minLat, maxLat, minLon, maxLon}`, decimal degrees, all optional |

- **`FIELDS_DOC`**: generated from `PHOTO_FIELDS`, grouping field names by type with the
  format above. Two more lines:
  - **Sortable**: computed with `is_sortable`.
  - **Full-text columns**: the TEXT fields' `entry_attr`.

  Each field's `FieldDef.hint` (D1) is shown after its name, e.g.
  `mediaType (photo|video)`, `exposureTime (seconds)`.
- **`FILTER_SYNTAX_DOC`**: the `filters` / `full_text_filter` grammar, shortened (§2),
  followed by `FIELDS_DOC`.
- **`SORT_SYNTAX_DOC`**: "`sort_by`: a sortable field (default `dateTaken`).
  `sort_order`: `asc` or `desc` (default `desc`)."

Wally's `agent.py` and Woof's `mcp_server.py` both import from this module. Delete Woof's
local copies and the "kept textually identical" comments in both files.

### 2. Shorter filter grammar

**File:** `tool_docs.py` → `FILTER_SYNTAX_DOC` (target about 1.0 KB, plus about 0.7 KB of
`FIELDS_DOC`)

- Replace the four examples (single field, `all`, `any`, nested) with one nested example
  that shows a leaf, `all` and `any`.
- Keep the tag rules (`|` hierarchy, a bare name matches at any level, case-insensitive,
  list is ANDed) with one example.
- `full_text_filter`: `{"query": "...", "columns": ["description"]}`, which can be
  combined with `filters`. Drop the reference to `list_search_fields` and the remark about
  `_score`; Woof never returns matches to the model.

### 3. Remove `list_search_fields`

- **Wally** (`agent.py`): remove the tool and its line in the `WallyAgent` docstring.
  `FIELD_FORMAT` stays in `tool_docs.py` for the generated doc.
- **Woof** (`mcp_server.py`): remove the tool, `_get_fields_raw` and its cache.
- **Toolkit** (`model/fields.py`): `label` becomes `hint` (§7).

### 4. Self-contained errors (Wally)

**File:** `packages/wally/src/wally/agent.py`. Each error lists the valid values itself.

| Location | Today | After |
|---|---|---|
| Unknown filter field (about line 458) | "Call list_search_fields to discover available fields." | "Valid fields: dateTaken, rating, …" |
| Unknown or unsortable sort field (about line 385) | "Call list_search_fields to discover sortable fields …" | "Sortable fields: dateTaken, rating, …" |
| Bad full-text column (about line 593) | "Use list_search_fields → full_text_search.fields …" | "Full-text columns: description" |

Also check the value-format errors (wrong type for a range, bad date string, bad GPS box).
Each should repeat the expected format from `FIELD_FORMAT`.

### 5. `search_photos` and `get_summary` (Woof and Wally)

- Remove "Use `list_search_fields` …" from both.
- `search_photos` Returns (Woof): `session_id` (pass to `browse_gallery`), `totalCount`,
  `errors`/`errorDetails`. Drop the sentences about pagination and server-side storage.
  Wally's Returns section describes matches and pages, and stays apart from its sort/filter
  text.
- `get_summary` Returns: keep only what the model can't infer from the JSON:
  - `mediaCount`, field ranges, facets;
  - tag counts are per hierarchy node, with ancestors included;
  - with no `library_name`, a list of `{name, summary}` (Woof only);
  - the results reflect the index, not the files on disk.

  Drop the per-type shapes (`date_range`, `string_facets`, `bool_counts`, …).

### 6. Other Woof tools: trim and fill gaps

**File:** `ouestcharlie-woof/src/woof/mcp_server.py`

- **`list_libraries`**: currently one line with no description of its result. Add: returns
  `libraries`, each with `name`, `path`, `type`; pass `name` as `library_name` to the
  other tools.
- **`browse_gallery`**: add a `Returns` line: `totalCount` after removing duplicates, and
  the gallery opens in the host. Shorten the rest.
- **`register_library`** (1.5 KB → about 0.6 KB): give the `excluded_tag_prefixes` rule
  and its default in two lines, and keep only the `reindexRequired` case in Returns.
  Mention that `index_library` must follow before searching.
- **`index_library`** (1.6 KB → about 0.9 KB):
  - Fix the first line, which has no full stop.
  - Drop the paragraph on internals ("writes XMP sidecars …, builds leaf manifests, … AVIF
    containers").
  - One line for `partition_scope` and one for `generate_thumbnails`.
  - Keep the warning that `force_extract_exif` is destructive.
  - Add a `Returns` line: a background session, with progress shown in the gallery and the
    summary sent back when it finishes.
- **`unregister_library`**: a shorter Returns section, no repeated sentences.

### 7. Toolkit: `hint`, `aspectRatio`, and `orientation` out of search

**Files:** `py-toolkit/src/ouestcharlie_toolkit/model/fields.py`, `model/entries.py`,
`index/schema.py`, `index/migrations.py`, `model/version.py`

**`FieldDef.hint` (D1)**
- Rename `label` to `hint`, and rewrite the values as the short text shown in the
  description:

  | Field | Hint |
  |---|---|
  | `tags` | `"\|"-separated path, case-insensitive` |
  | `mediaType` | `photo\|video` |
  | `exposureTime`, `durationSeconds` | `seconds` |
  | `focalLength` | `mm` |
  | `focalLength35mm` | `mm, 35mm equivalent` |
  | `aperture` | `f-number` |
  | `isoSpeed` | `ISO` |
  | `aspectRatio` | `displayed width ÷ height; <1 portrait, >1 landscape` |

  Fields whose name is enough (`make`, `lensModel`, `directory`, …) get no hint.

**`FieldDef.searchable` and `orientation`**
- `PHOTO_FIELDS` also decides which values go into `PhotoEntry.searchable` and the index
  (`model/entries.py`, `index/schema.py`), and the previews read `orientation` from there.
  So `orientation` stays in `PHOTO_FIELDS`.
- Add `searchable: bool = True` to `FieldDef`, and set it to `False` for `orientation`.
  A field with `searchable=False`:
  - is left out of `FIELDS_DOC`;
  - is rejected as a filter or sort key, with the "valid fields" error (§4);
  - is still stored, indexed and read back as before.

**`aspectRatio` field (D2)**
- Add a FLOAT_RANGE `FieldDef(name="aspectRatio", entry_attr="aspect_ratio")` with no
  `sidecar_attr`: it is derived, not written to the XMP sidecar.
- Compute it where `PhotoEntry.searchable` is built from the sidecar
  (`model/entries.py`):
  - photos: `width / height`, or `height / width` when `orientation` is 5, 6, 7 or 8
    (the EXIF values that rotate the image 90°);
  - videos: `width / height` (video dimensions are already stored as displayed);
  - `None` when width or height is missing or zero.
- Add the nullable `aspect_ratio` float column to `PHOTO_SCHEMA` and the row conversion
  (`index/schema.py`).

**Index migration**
- `SCHEMA_VERSION` 6 → 7. `LOWEST_SCHEMA_VERSION` stays at 6, because the change only
  adds a column (the policy in `model/version.py`).
- `migrate_table` today adds a missing column as all-null, so existing photos wouldn't
  match any `aspectRatio` filter until a full reindex. For `aspect_ratio`, fill the column
  from the existing columns in two steps:

  ```python
  await table.add_columns(
      {"aspect_ratio": "CAST(NULLIF(width, 0) AS DOUBLE) / NULLIF(height, 0)"}
  )
  await table.update(
      where="orientation IN (5, 6, 7, 8)",
      updates_sql={"aspect_ratio": "CAST(NULLIF(height, 0) AS DOUBLE) / NULLIF(width, 0)"},
  )
  ```

  The two steps are needed because Lance's `add_columns` doesn't accept `CASE`.
  - Tested on LanceDB 0.41.0 (locked) and 0.42.1 (latest): `CASE` in any form is
    rejected as "not supported SQL in lance".
  - Arithmetic, `CAST`, `NULLIF`, and `update(where=…, updates_sql=…)` work.
  - A missing or zero dimension gives NULL.
- Each step creates a table version, so a crash between them leaves the column filled
  but rotated photos not yet swapped. Re-running the `update` on the next open fixes this
  (it gives the same result if run again), so don't skip it just because the column
  exists. Simplest: run both steps only when the column is missing, and accept the rare
  partial state, which the next full reindex fixes. Decide during implementation.
- The `py-toolkit` floor (`lancedb>=0.33`) is below the versions tested. Raise it to
  `lancedb>=0.41`, the locked version.

### 8. Tests

- **Wally** (`tests/test_search_validation.py`, `tests/test_full_text_filter.py`):
  - Replace `assert set(_FIELD_FORMAT) == set(FieldType)` with: every type used in
    `PHOTO_FIELDS` has a `FIELD_FORMAT` entry.
  - Every searchable `PHOTO_FIELDS` name appears in `FIELDS_DOC` with its hint, and
    `orientation` does not.
  - The sortable line matches `is_sortable`.
  - A filter or `sort_by` on `orientation` is rejected with the "valid fields" error.
  - `aspectRatio` filter: a portrait photo stored landscape with orientation 6 matches
    `{max: 0.95}`, and doesn't match `{min: 1.05}`.
  - Update the three error tests that expect the text `list_search_fields`: they now check
    that the error lists valid names.
- **Woof** (`tests/test_mcp_server.py`):
  - Remove the `list_search_fields` tests (about lines 196–270).
  - The `search_photos` and `get_summary` descriptions contain Wally's `FILTER_SYNTAX_DOC`
    (by import, so the two servers can't drift apart).
  - No tool description mentions `list_search_fields`.
  - The total description length of all tools stays under 7.5 KB, to catch growth.
- **Toolkit** (`py-toolkit/tests`):
  - `aspect_ratio` computation: orientation 1 and 6 with the same stored size give
    inverse ratios; orientations 5–8 swap; a video uses width ÷ height; a missing or
    zero dimension gives `None`.
  - Migration: a version-6 table opened by the new code gets an `aspect_ratio` column
    filled from existing rows, with the same values as the Python computation.
  - Previews and thumbnails still receive `orientation`.
- Existing search and summary tests must still pass. The intended behavior changes are:
  the tool is removed, `orientation` is no longer a search field, and `aspectRatio` is
  added.

### 9. Documentation

**Design docs (monorepo)**
- `design/wally_LLD.md`:
  - Remove `list_search_fields` from the tool table (about line 218).
  - Update the `filters` and `sort_by` rows (about lines 42–45), which send the model to
    `list_search_fields`, to point to the generated field doc.
  - Name `tool_docs.py` as the single source for the descriptions that Woof and Wally
    share.
- `design/HLD.md`, section "Orientation and stored dimensions" (about lines 116–123):
  - Add that `aspect_ratio` is the displayed ratio, computed once at index time with
    this section's rule (swap the axes for orientation 5–8), so search never reads
    `orientation`.
  - Describe the `searchable` flag (`orientation` stored but not searchable) and schema
    version 7 with its in-place migration.

**Woof repo**
- `doc/design/woof_LLD.md` §3: it doesn't mention the tool. Add that the
  `search_photos`/`get_summary` descriptions come from `wally/tool_docs.py`.
- `README_DEV.md:7`: fix the tool list. It names a `get_status` that no longer exists,
  leaves out `get_summary`, and must not add `list_search_fields`.
- `README.md:82`: add aspect ratio (portrait, landscape, panorama) to "Search photo
  features (date, dimensions, GPS bounding box)".
- `browse-photos` skill (`plugins/woof-photo-workflows/skills/browse-photos/SKILL.md`):
  - Remove the two mentions of `list_search_fields`.
  - **Remove the field table.** The plugin README (`plugins/woof-photo-workflows/README.md`,
    about line 179) says Woof's tool descriptions are the source of truth and the skills
    don't restate the API. Once the descriptions list every field with its format and
    hint, the table only duplicates them.
- Check the `sort-enrich-photos-*` skills for mentions of the tool or the removed fields.
  None were found when this issue was written.

**Website (`ouestcharlie.github.io/docs/_posts`)**
- `2026-05-13-claude-how-to-step-by-step.md:133`: remove "*list search fields*" from the
  list of read-only commands to allow permanently. Check the screenshots in that post
  (e.g. `012.png`) for the tool name.
- `2026-07-10-Woof-is-different-to-other-mcp-servers.md:41`: in "date, rating,
  dimensions, orientation, tags…", replace "orientation" with "aspect ratio (portrait,
  landscape, panorama)".

**Checked, nothing to change:** the Wally and py-toolkit READMEs, the monorepo README,
both `AGENTS.md` files, `project/Mobile_vision.md`.

---

## Verification

- `make test` in the monorepo and the Woof test suite pass.
- Print the tool list from the Woof MCP server (`tools/list`):
  - `list_search_fields` is absent;
  - description size goes from about 13 KB to about 7 KB;
  - the `search_photos` text lists every field with its format.
- Manual check in Claude Code with the plugin:
  - "Show me photos from July 2024": three tool calls.
  - "Show the photos from <a place known only by its tag>": `get_summary` →
    `search_photos` → `browse_gallery`.
  - "Videos longer than one minute shot on a Nikon, sorted by length": correct fields and
    sort (`mediaType`, `durationSeconds`, `make`, `sort_by=durationSeconds`) on the first
    try.
  - A query with a misspelled field: the error lists the valid fields, and the retry
    succeeds without any other call.
  - "Show my portrait photos from last summer": `aspectRatio` `{max: …}` plus a date
    range. Phone photos shot upright appear, including ones stored landscape with an
    EXIF rotation.
  - "Show panoramas": `aspectRatio` `{min: 2}`.
- Open an existing version-6 library with the new build: it is migrated in place, and
  `aspectRatio` filters match photos indexed before the upgrade, with no reindex.
