# OEC-77b: Full index follows symlinked folders: duplicates, crash, endless walk

#status:open

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

## Context

Found while specifying [OEC-77](77_partitionScopePathCase.md) (its open point on symlinks).

The full `index_library` walks the library breadth-first from the root
(`packages/whitebeard/src/whitebeard/indexer.py`, lines 534–541). It queues every folder
`backend.list_dirs()` returns, except hidden ones. It has no symlink check and no record of
folders already visited.

`LocalBackend.list_dirs` (`packages/py-toolkit/src/ouestcharlie_toolkit/storage/local.py`,
line 298):
- returns symlinked folders, because `Path.is_dir()` follows links;
- resolves the folder it lists (`_resolve`, which follows links) and names each child
  from that resolved path. So `list_dirs("Link")`, where `Link → Target`, returns
  `Target/Sub`, not `Link/Sub`.

Reproduced on macOS with a library holding `Target/a.jpg` and `Target/Sub/b.jpg`:

| Symlink in the library | Result of a full `index_library` |
|---|---|
| `Link → Target` (inside the library) | `Link` is indexed as its own partition: `Target`'s photos appear twice in search. `Target/Sub` is queued twice (once from `Target`, once from `Link`) and indexed twice at the same time; both runs create the same XMP sidecar, and one photo failed with `FileExistsError`. |
| `Ext → ../ext` (a folder outside the library) | The whole run fails: `ValueError: Path 'Ext' escapes backend root`. Nothing after the error is indexed. |
| `Target/Up → ..` (a link to an ancestor) | The walk never ends (stopped after 40 s). |

Intended outcome: the full index never follows a symlinked folder. Each real folder is
indexed once, under its real path, and the run always ends.

Why skip rather than follow:
- **Link inside the library:** its target is already indexed under its real path. Following
  the link adds nothing but duplicates.
- **Link outside the library:** today it crashes the run, so no library relies on it.
  Indexing folders outside the library root would be a feature of its own (for example
  registering that folder as a library), with its own design.
- **Loop:** cannot happen.

---

## Changes

### 1. `list_dirs` never returns a linked folder

**File:** `packages/py-toolkit/src/ouestcharlie_toolkit/storage/backend.py` (protocol
docstring)

`list_dirs` returns the real subfolders of the prefix only. A symlink to a folder (or a
Windows junction) is not a subfolder of the library and is not returned.

**File:** `packages/py-toolkit/src/ouestcharlie_toolkit/storage/local.py` (`list_dirs`)

```python
# Before
return [p.relative_to(self.root).as_posix() for p in prefix_path.iterdir() if p.is_dir()]

# After
dirs = []
for p in prefix_path.iterdir():
    if p.is_symlink() or p.is_junction():
        if p.is_dir():
            _log.info("Skipping linked folder %r: links are not followed", rel(p))
        continue
    if p.is_dir():
        dirs.append(p.relative_to(self.root).as_posix())
return dirs
```

- `Path.is_junction()` exists since Python 3.12 (the packages require 3.14).
- `list_dirs` is the only way the walk discovers folders, and Whitebeard is its only
  caller, so the rule is set once, in the backend that can see links. `CloudMountedBackend`
  inherits it.
- A symlink to a file is not affected by this change (see Open points).

### 2. The walk queues each folder once

**File:** `packages/whitebeard/src/whitebeard/indexer.py` (`index_library`, lines
534–541)

A `seen` set: a path already queued is not queued again. With section 1 this never
triggers on `LocalBackend`; it keeps a duplicate or a loop from another backend (or from a
case where section 1 misses a link) from indexing a folder twice at the same time or
walking forever.

### 3. Indexes that already hold a linked partition

A library indexed before this change may have a partition keyed by the link (`Link`).
After the change, the walk no longer finds it, so the full index prunes it as stale: its
LanceDB rows and its `.ouestcharlie/Link/` directory, a real directory of its own, not the
target's. The target's partition and metadata are not touched. The XMP sidecars written
through the link are the target's own sidecars and stay. No migration step is needed.

### 4. Tests

**File:** `packages/py-toolkit/tests/storage/test_backend_local.py`

- `list_dirs` does not return a symlink to a folder inside the root, nor one to a folder
  outside it, and logs each at INFO.
- A Windows junction is not returned (Windows only).
- Real folders are returned as before.
- Skip the symlink tests where `os.symlink` is not allowed (Windows without developer
  mode).

**File:** `packages/whitebeard/tests/test_indexer.py`

- **Link inside:** library `Target/a.jpg`, `Target/Sub/b.jpg`, `Link → Target`. Partitions
  are exactly the real folders; each photo is indexed once; no errors.
- **Link outside:** `Ext → ../ext` with a photo. The run completes; `Ext` is not a
  partition.
- **Loop:** `Target/Up → ..`. The run completes (test wrapped in `asyncio.wait_for` so a
  regression fails instead of hanging).
- **Existing linked partition:** create it the old way (`index_partition(backend,
  "Link")`), run a full index. `Link` is pruned; `Target`'s LanceDB rows and
  `.ouestcharlie/Target/` are unchanged.

### 5. Documentation

| File | Change |
|---|---|
| `design/whitebeard_LLD.md` (line 41) | Walk step: "Hidden directories and linked folders (symlinks, junctions) are skipped. A linked folder inside the library is indexed under its real path; one outside the library is not indexed." |
| `design/py_toolkit_LLD.md` ("Backend Abstraction") | `list_dirs` returns real subfolders only; links are not followed. |
| Whitebeard `index_library` tool docstring (`agent.py`) and Woof's `index_library` description | "Symlinked folders are not followed." |

---

## Relation to OEC-77

OEC-77's `canonical_dir` follows a symlink that stays inside the library and returns its
target: with this issue, that is the key the full index uses for the folder. A scoped
reindex of `Link` therefore reindexes `Target`, consistent with the full index. A link
that leaves the library gives `None`, so the scope entry is reported "not found". Either
issue can be done first.

---

## Open points

- **Symlinked files.** `list_files` (glob) still returns a symlink to a photo. A link to a
  photo inside the library gives a second entry for the same photo; a link to one outside
  the library goes through `_resolve` and probably fails as a per-photo error. Not
  reproduced yet: check, then skip them the same way or leave as is.
- **Bind mounts and other loops without links** (Linux `mount --bind`, macOS firmlinks)
  are not detected by section 1. Section 2 does not stop them either, because each pass
  gives a longer path. Out of scope unless seen in practice.

---

## Verification

- `uv run --directory packages/py-toolkit pytest` and
  `uv run --directory packages/whitebeard pytest` pass on macOS and in Linux CI; the
  junction test runs on Windows.
- By hand: a library with a symlink to a folder inside it, one to a folder outside it, and
  one to an ancestor. `index_library` ends, logs the three skipped links, reports no
  errors, and search returns each photo once.
