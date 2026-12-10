# OEC-77: Scoped reindex adds a duplicate partition when the path is spelled differently

#status:done

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

## Context

`index_library` with a `partition_scope` (Woof) runs Whitebeard's `index_partition_scope`.
Each scope entry is checked with `backend.dir_exists()` and then used **as typed** as the
partition key: in LanceDB (`partition` column) and for `.ouestcharlie/<partition>/`.

On a case-insensitive filesystem (macOS APFS by default, Windows NTFS), `dir_exists`
accepts any letter case, and `Path.resolve()` keeps the case as typed. So a folder on disk
`2024/Trip`, reindexed with scope `2024/trip`, is indexed a second time under the key
`2024/trip`. Other spellings do the same on any filesystem: `2024/Trip/` (trailing slash)
and `./2024/Trip` are also stored as separate keys.

Reproduced on macOS: after a full index and three scoped runs, one folder appears as four
partitions in LanceDB: `2024/Trip`, `2024/trip`, `2024/Trip/`, `./2024/Trip`. Each holds a
copy of the folder's photos, so search returns every photo of that folder several times.
The metadata directory is not duplicated: the filesystem opens the same
`.ouestcharlie/2024/Trip/` for every spelling.

**Follow-on data loss.** The next full `index_library` prunes the extra keys as stale (they
are not in the tree walk). For each one, `_delete_partition_metadata` deletes
`.ouestcharlie/<key>/`. That directory **is** `.ouestcharlie/2024/Trip/`: for `2024/trip`
on a case-insensitive filesystem, and for `2024/Trip/` or `./2024/Trip` on any filesystem.
The live partition loses its manifest and thumbnails while its LanceDB rows stay.
Reproduced on macOS with `2024/trip`.

**Scope.** `partition_scope` is the only place where a typed path becomes a partition key.
The `partition` values that Wally and the renditions code receive come from the index (or
from Woof, which got them from the index), so they are already spelled as on disk.

**Where the fix belongs.** Whether two spellings name the same folder depends on the
storage (APFS and NTFS ignore case, Linux filesystems don't), so the answer belongs to the
`Backend`, not to Whitebeard. A local backend can also ask the OS for the spelling on disk
directly instead of guessing.

Intended outcome: every scope entry maps to the folder's spelling on disk, so a scoped run
never adds a partition key; a full index removes keys left by the bug without deleting live
metadata.

---

## Changes

### 1. `Backend.canonical_dir()`

**File:** `packages/py-toolkit/src/ouestcharlie_toolkit/storage/backend.py` (protocol)

```python
async def canonical_dir(self, path: str) -> str | None:
    """Return the folder's path as spelled in storage, or None.

    Args:
        path: Directory path relative to the backend root; "" is the root.
            A trailing slash and "." components are allowed.

    Returns:
        The backend-relative POSIX path of the folder as stored ("" for the
        root), with no trailing slash and no "." components. None for a
        missing path, a file, or a path outside the backend root.
    """
```

Two paths name the same folder exactly when their `canonical_dir` is equal (and not None).
`dir_exists` is kept as is.

`backend.py` holds only the declaration: the implementation, including the folder-name
matching, is in `local.py`.

### 2. `LocalBackend` implementation

**File:** `packages/py-toolkit/src/ouestcharlie_toolkit/storage/local.py`

- `canonical_dir`: `_resolve(path)` (root check, `..`, symlinks as today), `None` unless
  it is a directory, then the spelling on disk:
  - **macOS:** `fcntl.fcntl(fd, fcntl.F_GETPATH, …)` on the folder opened with
    `os.open(…, O_RDONLY)`. Checked: it returns the stored case and the stored Unicode
    form (NFD on disk for a name typed in NFC).
  - **Windows:** `os.path.realpath`, which asks the OS for the final path
    (`GetFinalPathNameByHandleW`), spelled as stored.
  - **Other platforms (Linux):** a component walk with `os.scandir`: for each component,
    an exact name wins; otherwise the single child whose name is equal after NFC +
    `casefold()` is taken. Linux has case-insensitive storage too (ext4/f2fs folders with
    casefolding, exFAT/FAT drives, SMB shares) and no API for it.
  - The result is made relative to the root and returned as POSIX.

  Why no single portable call: POSIX has no function that returns a path as spelled on
  disk. Checked on macOS (APFS), Python 3.14, for a folder `Photos/Trip` typed as
  `photos/TRIP` and a folder `Été` stored in NFD, typed in NFC:

  | API | Result | Why not used |
  |---|---|---|
  | `os.path.realpath`, `Path.resolve()` | as typed | On macOS and Linux Python resolves symlinks itself (`lstat`/`readlink`) and never asks the OS for stored names. |
  | `os.path.normcase` | as typed | Never reads the disk; on Windows it only lowercases. |
  | libc `realpath(3)` via `ctypes` | `Photos/Trip`, NFD | POSIX only requires resolving symlinks, `.` and `..`; returning stored names is macOS-specific. Same result as `F_GETPATH`, but needs `ctypes`. |
  | `fcntl.F_GETPATH` | `Photos/Trip`, NFD | **Used on macOS:** standard library, no `ctypes`. macOS only. |
  | `Path.glob(p, case_sensitive=False)` (3.12+) | `Photos/Trip`; `Été` typed in NFC: no match | Portable and does the walk, but misses Unicode-form differences, and `[`, `*`, `?` in folder names need escaping. |
  | `os.pathconf(p, 11)` (`_PC_CASE_SENSITIVE`, macOS) | `0` | Tells whether a folder ignores case, not how a name is spelled. |
- **The root is stored in its on-disk spelling** (same call in `__init__`). Today a library
  registered as `/users/x/photos` keeps that spelling, and the on-disk spelling of a
  subfolder (`/Users/x/photos/...`) would fail `relative_to(root)`.
- `CloudMountedBackend` inherits it.

### 3. Whitebeard: use the on-disk spelling for scope entries

**File:** `packages/whitebeard/src/whitebeard/indexer.py` (`index_partition_scope`)

Each entry is replaced by `await backend.canonical_dir(entry)` before indexing. Entries that
give `None` are reported as today ("not found", with the entry as typed). Entries that give
the same folder are indexed once.

```python
# Before
missing = [p for p in partition_scope if not await backend.dir_exists(p)]

# After
for entry in partition_scope:
    canonical = await backend.canonical_dir(entry)
    if canonical is None:
        missing.append(entry)
    elif canonical not in canonical_scope:
        canonical_scope.append(canonical)
...
partition_scope = canonical_scope
```

### 4. Whitebeard: prune leftover keys without deleting live metadata

**File:** `packages/whitebeard/src/whitebeard/indexer.py` (`_prune_deleted_partitions`)

For each stale key, `await backend.canonical_dir(key)`:

- It names a live partition (result in `indexed_paths`): the key is another spelling of
  that folder. Delete its LanceDB rows, never its metadata directory.
- Otherwise (folder gone, or a different folder): prune as today, metadata directory and
  rows.

This is exact on every filesystem. On Linux, `2024/trip` deleted next to a live `2024/Trip`
gives `None` and is fully pruned; `2024/Trip/` gives `2024/Trip` and only its rows go.

### 5. Tests

**File:** `packages/py-toolkit/tests/storage/test_backend_local.py`

`canonical_dir` returns:
- the path itself for an exact spelling, `""` for `""`;
- `2024/Trip` for `2024/Trip/` and `./2024/Trip`;
- `None` for a missing path, a file, `/abs`, `../x`;
- `2024/Trip` for `2024/trip` (skipped on a case-sensitive filesystem);
- the stored Unicode form for a name typed in the other form (skipped where the filesystem
  does not treat NFC and NFD as one name);
- relative paths when the backend root was given in another case (skipped on a
  case-sensitive filesystem).

The folder-name matching (`_match_dir_name`): exact name wins, single folded match,
Unicode form folded, several or no matches give None. The listing walk
(`_spelling_by_listing`), tested directly so it also runs on macOS: stored case on a
case-insensitive filesystem; exact name kept when two folders differ only by case
(case-sensitive filesystem only).

**File:** `packages/whitebeard/tests/test_indexer.py`

- `test_index_partition_scope_uses_on_disk_spelling`, parametrized over `2024/Trip`,
  `2024/Trip/`, `./2024/Trip`, `2024/trip`, `2024/TRIP`: after a full index, a scoped run
  with the variant (plus `2024/Trip`) indexes one partition and leaves the LanceDB
  partition set unchanged. The other-case variants are skipped on a case-sensitive
  filesystem.
- `test_index_library_prunes_spelling_variant_keeping_metadata`, parametrized over
  `2024/Trip/` (runs everywhere) and `2024/trip` (skipped on a case-sensitive filesystem):
  creates the duplicate the way the bug did (`index_partition(backend, variant)`), runs a
  full `index_library`, and checks that the variant key is gone from LanceDB, `2024/Trip`
  is kept, and `.ouestcharlie/2024/Trip/` still holds the same files.
- On a case-sensitive filesystem: `2024/Trip` and `2024/trip` both indexed, `2024/trip`
  deleted from disk; a full index prunes its metadata directory and keeps `2024/Trip`'s.

### 6. Documentation

| File | Change |
|---|---|
| `design/py_toolkit_LLD.md` | "Backend Abstraction": `canonical_dir` is how callers turn a typed path into the key used everywhere else; `LocalBackend` asks the OS (`F_GETPATH` on macOS) or rebuilds the path from listings; the root is stored in its on-disk spelling. |
| Whitebeard `index_partition_scope` tool docstring (`agent.py`) | `partition_scope`: "Entries are matched to the folder's spelling on disk." |

---

## Open points

- **Symlinked folders.** `_resolve` follows symlinks, so `canonical_dir` of a symlink
  inside the library returns its target, and of one leaving the library returns `None`.
  The full index currently follows symlinked folders and keys them by the link (with
  duplicates, a crash on links outside the library, and an endless walk on loops).
  [OEC-77b](77b_symlinkedFoldersInFullIndex.md) makes it skip them, so the target is the
  key everywhere, consistent with `canonical_dir`. No change needed here.

---

## Implementation

- **2026-12-02:** an earlier draft (helper `_canonical_dir` inside Whitebeard, a `_fold`
  guard in the prune step) was discarded, never committed. The `_fold` guard still deleted
  the live metadata for a `2024/Trip/` key, and kept orphan metadata on a case-sensitive
  filesystem.
- **2026-12-06:** sections 1–6 implemented in the working tree (not committed).
  py-toolkit 582 passed / 2 skipped, Whitebeard 109 passed / 1 skipped (the skips are the
  case-sensitive-only tests, on macOS), Wally 223 passed; ruff and mypy clean. Without the
  Whitebeard changes, the 8 new Whitebeard tests that run on macOS fail. Changes from the
  spec:
  - **Fold rule:** `storage` is the lowest layer (`tests/test_architecture.py`) and cannot
    import `model.tags.fold`. Folder names are compared with a private
    `_fold_name` in `local.py` instead: NFC, then `casefold()` (`lower()` in
    `model.tags.fold` is only there to agree with DuckDB).
  - **No generic helper.** The spec's `canonical_dir_by_listing` (a walk with `list_dirs`
    for backends with no native call) was written, then dropped: no such backend exists
    (`CloudMountedBackend` inherits `LocalBackend`), and `backend.py` keeps only abstract
    declarations. The matching (`_fold_name`, `_match_dir_name`) is private to
    `local.py`. A future backend gets its own implementation, or the helper back, when
    needed.
  - **Windows:** first used the listing walk. Once Windows CI existed (OEC-73c), switched
    to `os.path.realpath`, with a Windows-only test that checks the assumption directly
    (`test_realpath_returns_stored_case_on_windows`, compares strings: `WindowsPath`
    equality ignores case). The `canonical_dir` case tests also run on Windows (NTFS
    ignores case).
- **2026-12-06, CI on Linux, macOS and Windows** (OEC-73c, run `47707027853`, commit
  `02a7131`): all jobs pass. On Windows, `test_realpath_returns_stored_case_on_windows`,
  the `canonical_dir` stored-case tests and the root-in-other-case test ran and passed:
  `realpath` returns the stored case. On Linux, the case-sensitive tests (other case is
  `None`, exact name kept, orphan metadata pruned) ran and passed. PR #25.
- **Remaining (Verification):** the manual checks through Woof on macOS (scoped reindex
  with `2024/trip` and `2024/Trip/`; full index on a library already hit by the bug).
  - **A component the walk cannot match** although the folder exists (storage that folds
    names some other way) is kept as typed instead of giving `None`: the folder exists, so
    "not found" would be wrong.
  - **Root:** `LocalBackend.__init__` stores the root through `_spelling_on_disk`. Checked
    that `F_GETPATH` keeps `/Users/...` (not the firmlink target
    `/System/Volumes/Data/...`).
  - The Windows `\\?\` prefix handling of `_resolve` moved to `_strip_extended_prefix` /
    `_is_within`, also used by `canonical_dir`.
  - Extra tests: the listing walk (`_spelling_by_listing`) is tested directly so it runs on
    macOS and Windows too; `./2024/Trip` added to the prune variants.

---

## Verification

- `uv run --directory packages/py-toolkit pytest` and
  `uv run --directory packages/whitebeard pytest` pass in CI on macOS and Windows (the case
  tests run) and Linux (the case tests skip, the slash and case-sensitive tests run).
- Windows CI: `test_realpath_returns_stored_case_on_windows` passes. If it fails, Windows
  goes back to the listing walk.
- On macOS: full index of a library with folder `2024/Trip`, then Woof `index_library` with
  `partition_scope=["2024/trip"]` and `["2024/Trip/"]`. LanceDB still lists only
  `2024/Trip`; search returns each photo once.
- On a library already hit by the bug: one full `index_library` reports the extra keys in
  `partitionsDeleted`, and the gallery still shows the folder's thumbnails afterwards. -> CONFIRMED
