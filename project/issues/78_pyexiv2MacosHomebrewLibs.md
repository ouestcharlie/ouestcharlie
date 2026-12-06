# OEC-78: pyexiv2 on macOS needs Homebrew libraries: EXIF extraction fails without them

#status:draft

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

## Context

Found by [OEC-73c](73c_ciMacosWindows.md): the first py-toolkit CI job on macOS failed in
`tests/media/photo/test_photo.py`:

```
OSError: dlopen(.../site-packages/pyexiv2/lib/libexiv2.dylib, 0x0006):
Library not loaded: /opt/homebrew/opt/inih/lib/libINIReader.0.dylib
```

**Cause.** The macOS arm64 wheel of pyexiv2 (2.16.1, the version in `uv.lock`) ships
`libexiv2.dylib`, which refers to Homebrew libraries by absolute path instead of bundling
them (`otool -L`):

| Library | Homebrew formula |
|---|---|
| `/opt/homebrew/opt/brotli/lib/libbrotlidec.1.dylib`, `libbrotlicommon.1.dylib` | `brotli` |
| `/opt/homebrew/opt/gettext/lib/libintl.8.dylib` | `gettext` |
| `/opt/homebrew/opt/inih/lib/libINIReader.0.dylib`, `libinih.0.dylib` | `inih` |

pyexiv2's own `exiv2api.so` depends only on `libexiv2` and system libraries. pyexiv2's
README says its macOS build uses Exiv2's official `exiv2-0.28.9-Darwin-arm64` release, so
these paths probably come from that upstream build. The GitHub macOS runner has `brotli` and
`gettext` but not `inih`, hence only `inih` in the error. A Mac without Homebrew, or with
Homebrew but none of these formulas, misses all of them.

**Where pyexiv2 is used.** py-toolkit imports it lazily, in `Photo._read_exif`
(`packages/py-toolkit/src/ouestcharlie_toolkit/media/photo/photo.py`, line 64): EXIF
extraction for every photo format except HEIF/HEIC (which uses `read_heif_exif`). It runs
when a photo has no XMP sidecar yet, or with `force_extract_exif`.

**Likely effect for users** (not reproduced yet on a Mac without these libraries): a first
index of a library on such a Mac fails EXIF extraction for every non-HEIF photo with no
sidecar (JPEG, PNG, RAW, …). Whitebeard catches the error per photo
(`packages/whitebeard/src/whitebeard/indexer.py`, line 270), so the run completes, but
those photos are reported as errors and not indexed. HEIF/HEIC photos and photos that
already have a sidecar are not affected.

**Why no CI caught it.**
- The monorepo CI ran only on Linux before OEC-73c.
- Woof's integration tests run on macOS with the same pyexiv2 wheel and pass, but never
  load pyexiv2: `test_hierarchical_tags` indexes a JPEG that already has a sidecar (no EXIF
  extraction) and the Whitebeard tests index an empty library.
- On developer Macs with Homebrew, the libraries happen to be installed.

**Interim workaround (done in OEC-73c).** `ci.yml` runs `brew install inih` on the macOS
jobs, with a comment pointing here. It fixes CI only.

Intended outcome: EXIF extraction works on a Mac with nothing but the installed packages,
and a Woof integration test proves it on every system.

---

## Changes

### 1. Confirm the impact

On a Mac without Homebrew (or a macOS runner after `brew uninstall inih brotli gettext`,
if nothing else depends on them there), install Woof as a user does and index a folder
with one JPEG that has EXIF and no sidecar. Record what the user sees: the error count and
message in the `index_library` result, and whether the photo is searchable.

### 2. Fix: options to decide

| Option | How | For | Against |
|---|---|---|---|
| A. Repair the wheel ourselves | Copy the five libraries into `pyexiv2/lib/` and rewrite the paths with `install_name_tool` (what `delocate` does), at install time or in Woof's MCPB bundle build | Works with the pyexiv2 we use today | Patches another project's binary; has to be redone on every pyexiv2 or Homebrew bottle change; ships LGPL `gettext` code, to check |
| B. Fix upstream | Report to pyexiv2 (and, if the paths come from Exiv2's release, to Exiv2) asking for `delocate` on the macOS wheel | Clean, benefits everyone | Out of our control and timeline; needs A or C meanwhile |
| C. Read EXIF elsewhere | Move EXIF extraction to `ouestcharlie-imageproc` (Rust, wheels we build per platform with static linking), or to a pure-Python or self-contained library, and drop pyexiv2 | Removes the dependency for good | A real design change: field coverage (EXIF, maker notes, all photo formats) must match what pyexiv2 gives today |
| D. Document the requirement | `brew install brotli gettext inih` in the macOS install instructions, and a clear error when the import fails | Small | Most users of the Claude Desktop extension don't have Homebrew; a setup step most will miss |

Recommendation to discuss: B in any case; D right away (a clear error is useful whatever
else is chosen); then A or C. C needs its own spec.

### 3. Clear error when pyexiv2 cannot load

**File:** `packages/py-toolkit/src/ouestcharlie_toolkit/media/photo/photo.py` (`_read_exif`)

Whatever the fix, an `OSError` from `import pyexiv2` should give one clear message (for
example "EXIF reader could not load (missing system library …); see <link>") instead of
the raw `dlopen` text repeated for every photo. Whether the indexer should then stop the
run or keep going photo by photo: to decide.

### 4. Woof integration test that extracts EXIF

**Repo:** `ouestcharlie-woof`, `tests_integration/`

Index one photo with real EXIF (camera model, date taken) and no sidecar, then search for
it by an EXIF field. Woof's macOS, Linux and Windows jobs then load pyexiv2 as installed
for users. Without the CI's `brew install inih` (Woof's CI has none), this test would have
caught the problem.

### 5. Remove the CI workaround

Once the fix is in, remove the `Install inih (macOS, for pyexiv2)` step from `ci.yml`
and check that the macOS jobs still pass.

### 6. Documentation

| File | Change |
|---|---|
| Woof install docs / README | macOS requirement if D is kept; removed once fixed. |
| `design/py_toolkit_LLD.md` | Where EXIF comes from, if C changes it. |

---

## Verification

- Section 1 reproduces the failure on a Mac without the libraries, before the fix.
- After the fix, the same steps index the JPEG with its EXIF fields and no error.
- The Woof integration test of section 4 passes on macOS, Linux and Windows.
- The monorepo macOS CI jobs pass without the `brew install inih` step.
