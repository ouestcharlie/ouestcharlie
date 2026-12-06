# OEC-73c: Run the py-toolkit, Whitebeard and Wally tests on macOS and Windows in CI

#status:ongoing

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

## Context

Follow-up to [OEC-73](73_monorepoUvWorkspace.md). The monorepo `ci.yml` runs one job per
package (`py-toolkit`, `whitebeard`, `wally`), all on `ubuntu-22.04`: tests, mypy, build.
`publish.yml` reuses `ci.yml` and publishes the wheels it built.

This did not start with OEC-73:
- Whitebeard and Wally only ever ran CI on Linux.
- py-toolkit had a macOS Intel / macOS arm64 / Linux / Windows matrix until 2026-05-03
  (commit `f88cf79`, "Fix build"). That matrix was for building and testing the Rust
  image-proc wheels; once image-proc moved to its own repo, py-toolkit's CI went Linux-only.

Today, macOS and Windows are covered only indirectly: Woof's `build.yml` runs its
`tests_integration/` on macOS, Linux and Windows, with the three packages installed as
wheels built from the monorepo's default branch. Code those integration tests reach runs on
all three systems; the packages' own unit tests do not.

Yet the packages have code that behaves differently per platform, tested only on Linux in
CI (and on the developer's macOS by hand):
- `storage/local.py`: cross-process locking (`fcntl.flock` vs `msvcrt.locking`),
  `_atomic_replace` retries on Windows, the `\\?\` extended-length prefix.
- `storage/cloud_mount.py`: read retries for Windows Cloud Files placeholders.
- mypy checks only the branches for the platform it runs on (`sys.platform` checks), so
  the `darwin` and `win32` branches are never type-checked in CI.

Intended outcome: each package's tests and mypy run on Linux, macOS and Windows on every
pull request and before every release.

---

## Changes

### 1. OS matrix in `ci.yml`

**File:** `.github/workflows/ci.yml`

```yaml
# Before
runs-on: ubuntu-22.04
strategy:
  fail-fast: false
  matrix:
    package: [py-toolkit, whitebeard, wally]

# After
name: ${{ matrix.package }} (${{ matrix.os }})
runs-on: ${{ matrix.os }}
strategy:
  fail-fast: false
  matrix:
    package: [py-toolkit, whitebeard, wally]
    os: [ubuntu-22.04, macos-latest, windows-latest]
```

- 9 jobs instead of 3. `fail-fast: false` stays, so one OS failing does not hide the
  others.
- **No Intel macOS.** For Python 3.14, `lancedb` (0.41.0), `pyexiv2` (2.16.1) and
  `ouestcharlie-imageproc` (3.0.1) publish no `macosx_x86_64` wheel (checked in
  `uv.lock`), so the packages cannot be installed there. All other native dependencies
  (`duckdb`, `pyarrow`, `pillow`, `pillow-heif`, `av`, `blake3`, `tzfpy`) have wheels for
  the three chosen runners.
- **Same steps on every OS.** Install uv, `uv sync --locked --package … --no-editable
  --group dev`, pytest, mypy. The commands have no shell-specific syntax, so the default
  shell (PowerShell on Windows) works; set `shell: bash` on the steps only if it does not.
- **mypy on every OS**, so the `darwin` and `win32` branches get type-checked.

### 2. Build and upload only once

**File:** `.github/workflows/ci.yml`

The wheels are pure Python (`py3-none-any`), so one build is enough. The `Build` and
`upload-artifact` steps run only on the Linux job
(`if: matrix.os == 'ubuntu-22.04'`): with three jobs per package uploading `dist-<package>`,
the artifact names would collide and the upload would fail.

### 3. Releases wait for all three systems

**File:** `.github/workflows/publish.yml` (no change)

`publish.yml` reuses `ci.yml`, so after this change a release needs the tests to pass on
Linux, macOS and Windows. This is intended: a wheel is not published if it fails on a
system users run. If a Windows or macOS job turns out flaky, rerun the failed job ("Re-run
failed jobs"), as for a failed upload (OEC-73, Decision 6).

### 4. Fix what fails on the new systems

The first run will show which tests assume Linux. Fix them in the same PR, or, where a
test cannot apply to a system, skip it with a reason that names the system. Known points
to check:
- Paths built as strings with `/` and compared to `Path` objects (Windows uses `\`).
- File locking and file replacement on Windows (held handles, `PermissionError`).

### 5. Branch protection

If `master` has required status checks, their names change (`py-toolkit` →
`py-toolkit (ubuntu-22.04)`, …). Update the required checks in the repository settings in
the same step, or pull requests cannot be merged.

### 6. Documentation

| File | Change |
|---|---|
| `AGENTS.md` ("Testing & Validation") | CI runs every package on Linux, macOS (arm64) and Windows. |
| `design/HLD.md` ("Code Organization") | CI: one job per package and system; builds once, on Linux. |
| `project/issues/73_monorepoUvWorkspace.md` | Section 6: link to this issue. |

---

## Cost

Public repositories get standard GitHub-hosted runners (Linux, macOS, Windows) at no cost.
If the repository is private, macOS minutes count 10× and Windows 2× against the plan's
quota. To check before merging. Wall time: the jobs run in parallel; Windows and macOS
`uv sync` are slower than Linux, so a pull request's CI takes a few minutes longer.

---

## Implementation

- **2026-12-06:** implemented in the working tree (not committed), next to the OEC-77
  changes so one pull request runs OEC-77's tests on the three systems.
  - `ci.yml`: OS matrix (section 1); build and upload only on `ubuntu-22.04` (section 2).
  - **Repository checked:** public (standard runners free, see Cost); `master` has no branch
    protection and no rulesets, so section 5 needs nothing.
  - **mypy pre-check:** `mypy --platform win32|linux|darwin` run locally for the three
    packages. Only Windows failed: 6 errors in `storage/local.py`, the Windows
    `_CrossProcessLock` (`self._fd = None` with no type, so mypy typed it `None`). Fixed
    as in the POSIX class: `self._fd: IO[str] | None`, and `assert self._fd is not None` in
    `__exit__`. The three platforms are now clean.
  - Docs (section 6) updated: `AGENTS.md`, `design/HLD.md`, OEC-73 section 6.
  - **First CI run, macOS:** py-toolkit failed to load pyexiv2 (`libINIReader.0.dylib`
    missing): its macOS wheel links Homebrew libraries by absolute path. Workaround: a
    macOS-only `brew install inih` step in `ci.yml`. The user-facing problem is
    [OEC-78](78_pyexiv2MacosHomebrewLibs.md).
  - **First CI run, Windows:** 5 py-toolkit XMP store tests failed with
    `UnicodeEncodeError` on `\ufeff`: the tests wrote XMP packets (whose header holds a
    BOM) with `write_text()` and no encoding, so Windows used cp1252. Test-only: the
    product writes sidecars as UTF-8 bytes. Fixed by `encoding="utf-8"` on every XMP file
    the tests write or read. Checked locally with `-X warn_default_encoding`: the other
    default-encoding text I/O is ASCII-only or writes nothing.
  - **Section 4 done:** run `47707027853` (commit `02a7131`): the 9 jobs pass (py-toolkit,
    Whitebeard, Wally × Linux, macOS, Windows). PR #25, together with OEC-77.
  - **Remaining (Verification):** the first release tag published through the 9-job
    matrix.

---

## Verification

- A pull request touching `packages/` shows 9 jobs, all green.
- Tests skipped on a system say why, naming the system.
- The macOS job's mypy run type-checks the `darwin` branch of `storage/local.py` (for
  example, temporarily break it in a scratch branch and see the job fail).
- A release tag publishes the three packages after all 9 jobs pass, with one wheel and
  one sdist per package, as before.
