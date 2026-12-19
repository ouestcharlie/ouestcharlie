# OEC-80 review: leaner search tool descriptions

Code review of branch `feature/oec-80_leanerSearchToolDescriptions` against `master`, 2026-12-19.

- **ouestcharlie** (this repo): commits "OEC-80 draft" and "Adding MCP inspectors for Wally and Whitebeard".
- **ouestcharlie-woof**: commits "Lighter browse-photos skill, only 3 turns", "OEC-80 draft" and "Adding MCP inspector + fix get_summary return type". Woof findings are in the second part.

Tests at review time, all passing:

- ouestcharlie: py-toolkit 590 passed, 3 skipped; wally 235 passed; whitebeard 109 passed.
- ouestcharlie-woof: `tests/` 378 passed; `tests_integration/test_startup.py -k FullStack` 2 passed.

Also checked by hand: a version-6 index, both empty and with rows, opened with the new code gets an `aspect_ratio` column of type `double`, filled correctly, and a later `upsert_partition` writes correct values.

## Release blocker (both repos)

**The package versions are not bumped.**

- Wally, Whitebeard and py-toolkit are still at `0.18.0`, which is already released (tag `v0.18.0`) and has no `wally.tool_docs` module.
- Woof imports `from wally.tool_docs import ...` (`ouestcharlie-woof/src/woof/mcp_server.py:18`) but still requires `ouestcharlie-wally~=0.18` (`ouestcharlie-woof/pyproject.toml:29`).
  - A PyPI install of the new Woof next to Wally 0.18.0 fails with `ModuleNotFoundError: wally.tool_docs`, and the server never starts.
  - It works locally only because `[tool.uv.sources]` points to the editable monorepo.
- The toolkit moves to `SCHEMA_VERSION = 7` under the same 0.18.0 version number. The released 0.18.0 Wally would then refuse a library re-indexed by the new Whitebeard ("index newer than supported").

Fix: bump the monorepo packages (e.g. 0.19.0), release them, then require `ouestcharlie-wally~=0.19` in Woof. The spec's "Release" note says this, but nothing in the code does it yet.

**Decision: deferred, not part of OEC-80.** The version bump is done once everything is merged and validated and the 0.19 scope is complete. Until then, Woof must not be released to PyPI against the 0.18.0 packages.

## ouestcharlie findings

Resolution: 3, 6 and 7 (first point) fixed; 1, 2, 4, 5 and the other points of 7 discarded.

1. *Discarded.* **A failed migration is never retried.** `packages/py-toolkit/src/ouestcharlie_toolkit/index/migrations.py:33-36` and `:52-61`. Medium confidence.
   - `_add_derived_column` runs `add_columns` and then `update` inside one `try`.
   - If `add_columns` succeeds and `update` fails (crash, a commit conflict with a concurrent Whitebeard writer, a cloud-mount I/O error), rows with orientation 5–8 keep the unswapped ratio. Their value is above 1, so portrait phone shots are missed by `aspectRatio {max: 0.95}`.
   - The next open skips the column because it already exists, and incremental re-indexing skips photos that are already indexed. Only a full re-index repairs it.
   - The warning logged in that case ("could not add column") is wrong, since the column was added.
   - Cheap hardening: re-run the idempotent `update` whenever the column exists but the stored schema version is still below 7.

2. *Discarded.* **The first search after upgrading rewrites the index.** `migrations.py` is called from `lance_index.py:71` on every open, including Wally's read-only search path.
   - Before this branch, a migration only added empty (all-null) columns, a cheap metadata change.
   - Now the first Wally search after an upgrade computes a value for every row and rewrites the rotated rows. On a large or cloud-mounted library that search is slow, and the read-only agent writes to the index.
   - Option: let only the writer (`create_if_missing=True`) fill derived columns. The catch: Wally's aspect-ratio filter would then match nothing until Whitebeard runs.

3. *Fixed.* **Missing end-to-end test.** Spec §8 asks for a search test where a photo stored landscape with orientation 6 matches `aspectRatio {max: 0.95}` and does not match `{min: 1.05}`, through `search_photos` on a real index. Today the pieces are only covered by separate unit tests (`test_search_validation.py`, `test_where_clause.py`, value computation, migration).
   - Fixed: `test_aspect_ratio_filter_uses_displayed_orientation` in `packages/wally/tests/test_searcher.py` parses the tool's JSON filter, writes rows to a real LanceDB index and checks a 4032×3024 orientation-6 photo matches `{max: 0.95}` but not `{min: 1.05}`.

4. *Discarded.* **Nit: badly indented descriptions.** `packages/wally/src/wally/agent.py:104-108` and `:190-196`.
   - `FILTER_SYNTAX_DOC` and `SORT_SYNTAX_DOC` are put into the docstrings at 16 spaces, but their continuation lines are indented only 4 spaces.
   - Wally's raw `MCPServer` sends the docstring unparsed, so `full_text_filter:` and `sort_order:` end up at column 0, out of step with the `Args:` block.
   - Only visible in raw Wally clients such as the Inspector, because Woof re-parses the text. Reuse Woof's `_arg_doc`, or use `textwrap.indent`.

5. *Discarded.* **Nit: error messages may list the wrong names.** `agent.py:221-223` and `:297-301`. The messages list valid names from the global `PHOTO_FIELDS` (`searchable_fields()`, `sortable_field_names()`), while validation uses the `field_config` passed in. They differ only if someone passes a custom config.

6. *Fixed.* **Nit: departures from the spec.** `packages/py-toolkit/src/ouestcharlie_toolkit/model/fields.py:123-128`.
   - Spec D1 gives `tags` the hint `"|"-separated path, case-insensitive`. The implementation has none; the tag rules are in `FILTERS_DOC`.
   - The full-text column list is in `FULL_TEXT_FILTER_DOC` rather than `FIELDS_DOC`.
   - Both are reasonable; note them in the spec's implementation notes.
   - Fixed: both noted in the spec's implementation notes.

7. *First point fixed, others discarded.* **Nit: Makefile inspector targets.**
   - `INSPECT_CONFIG` wraps `'$(BACKEND_CONFIG)'` in single quotes, so a config value containing a single quote breaks the command.
     - Fixed: `BACKEND_CONFIG` is exported and read from the environment (`"$$BACKEND_CONFIG"`), so quotes in the JSON survive.
   - The `printf` JSON escapes nothing, so a `PHOTOS` folder name containing `"` or `\` produces invalid JSON.
   - `@modelcontextprotocol/inspector@2.13.0` exists on npm; its `--web`, `--transport http` and `--server-url` flags were not verified.

Checked with no issue:

- `list_search_fields` is gone from both servers, with no leftover references in code, tests, skills or the website posts.
- Nothing still uses the removed `FieldDef.label`.
- `orientation` is still stored and still reaches previews and thumbnails; it is rejected as a filter or sort key.
- The lazy toolkit shortcuts (`__getattr__`) work with `from ouestcharlie_toolkit import X`.
- `LOWEST_SCHEMA_VERSION` stays at 6, so the supported range is 6–7 as documented.
- `lancedb>=0.41` is reflected in `uv.lock`.

## ouestcharlie-woof findings

No correctness bugs found in the Woof code apart from the release blocker above.

Resolution: 1, 2, 5 and 8 fixed; 3, 4, 6 and 7 discarded.

1. *Fixed.* **The `get_summary` description is ambiguous.** `src/woof/mcp_server.py:254-263`. High confidence.
   - "in a list of `{"name", "summary"}`, one per library" is attached to the sentence about tag counts, so it reads as if the tag counts come back in the list.
   - It never says the result is a list even when `library_name` is given, which is new on this branch (it used to be the bare summary). A model calling `get_summary(library_name=X)` may look for `result.mediaCount` at the top level instead of `result[0].summary`.
   - The `{"error": ...}` entry for a failing library is no longer described.
   - Fix: give the shape its own sentence, e.g. "Returns a list of `{"name", "summary"}`, one per library (one entry when `library_name` is given); a failing library has `{"error": ...}` as its summary."
   - Fixed: the description now has that sentence, and each summary's contents are described separately.

2. *Fixed.* **Nit: the tool description and the skill disagree on when to call `get_summary`.** `mcp_server.py:256-257` says "use it to learn the library's tags and date range before searching". The new browse-photos `SKILL.md` says to call it only when unsure of the search terms. Hosts without the plugin (Claude Desktop extension, Goose) follow the tool text and make an extra call on every search, the turn this issue set out to remove. Suggestion: "use it when tags or the date range must match the library's own spelling".
   - Fixed: suggestion applied in the tool description.

3. *Discarded.* **Nit: the size test doesn't measure the full payload.** `tests/test_mcp_server.py` `test_tool_list_stays_small` measures only `description` and `inputSchema` (cap 8,000). The real `tools/list` payload with `outputSchema`, annotations and meta is about 9.1 KB, so output-schema growth goes uncaught. The spec says 7.5 KB; the implementation notes acknowledge 8,000.

4. *Discarded.* **Nit: `_arg_doc` relies on a hard-coded 20-space indent.** `mcp_server.py:30-34`. Re-indenting `_search_photos_tool.__doc__` would break the parsing. `test_search_photos_arguments_use_wally_docs` catches it; a comment pointing to that test would help.

5. *Fixed.* **Nit: deprecated attribute names.** `tests/test_mcp_server.py:280` uses `mcp_tool.inputSchema` / `outputSchema`, which raise `FastMCPDeprecationWarning`. Use `input_schema` / `output_schema`, as `_tool_specs` already does.
   - Fixed: both tests use `input_schema` / `output_schema`; no `FastMCPDeprecationWarning` left in `test_mcp_server.py`.

6. *Discarded.* **Nit: the skill overstates `get_summary`.** `plugins/woof-photo-workflows/skills/browse-photos/SKILL.md` says it "returns each library's name with its tag facets and date range". A library that isn't indexed or can't be reached returns `{"error": ...}` instead, and the skill doesn't say what to do then.

7. *Discarded.* **Edge case, low confidence.** If Wally ever returns text that isn't JSON, `agent_client.py` passes back a raw string. That no longer fits `get_summary`'s typed output schema (`summary: dict[str, Any]`), so the call could fail output validation where it used to return the string.

8. *Fixed.* **Pre-existing: stale wording.** `AGENTS.md:74` says `get_summary` swallows `AgentError` "as a null result". It returns an `{"error": ...}` entry, now inside the list.
   - Fixed: `AGENTS.md` now says that.

Checked with no issue:

- Nothing in Woof, the plugin skills or the website reads `get_summary`'s result, so the change to a list breaks no callers. External MCP clients that relied on the old shape will see the change.
- The skill's tool calls match the current signatures: `list_libraries`, `get_summary()` with no arguments, `search_photos` with `full_text_filter`, `browse_gallery(session_ids, query_summary)`.
- Neither skill mentions `list_search_fields` or `orientation`.
- `tests_integration/test_startup.py`: dropping the `list_search_fields` test is right, and switching the thumbnail-proxy test's trigger to `get_summary` works.
- The real `tools/list` output: FastMCP attaches each `Args:` entry to the right parameter, `list_search_fields` is absent, and `get_summary`'s output schema has typed items.
- Importing `woof.mcp_server` does not load `lancedb`, `pyarrow` or `wally.agent`.

## Suggested order

1. Later, at the 0.19 release (deferred, see above): bump the monorepo packages to 0.19.0, release them, then require `~=0.19` in Woof.
