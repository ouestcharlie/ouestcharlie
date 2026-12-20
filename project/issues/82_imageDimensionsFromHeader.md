# OEC-82: Image width/height from the decoded header, not stale EXIF tags

#status:draft

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

## Context

`Photo._read_exif` / `extract_exif`
([`photo.py`](../../packages/py-toolkit/src/ouestcharlie_toolkit/media/photo/photo.py),
around lines 146–171) takes `width`/`height` from the EXIF dimension tags
(`Exif.Photo.PixelXDimension` / `Exif.Image.ImageWidth` and the Y/Length pair) and only
reads the image header with Pillow when those tags are missing (OEC-47).

The EXIF tags can be **present but wrong**: they describe the image the camera
produced, and some devices and editors change the pixels without updating them. A
frequent case: an iPhone JPEG shot in the 16:9 format (or cropped in the Photos app)
holds 4032 × 2268 pixels, but its EXIF still says 4032 × 3024, the full 4:3 sensor.
Re-encoders, crop tools and lossless rotators (e.g. `jpegtran -copy all`) leave the
same kind of stale tags.

The wrong size then spreads everywhere `width`/`height` are used:

- the XMP sidecar and the Lance index;
- `aspect_ratio` (`displayed_aspect_ratio`): search by portrait / landscape /
  panorama gets the item wrong (a 16:9 photo indexed as 4:3);
- the gallery: Preview sizes the photo box from the metadata, so the photo is
  letterboxed inside a box of the wrong shape and the caption overlay sits above the
  photo instead of on it (worked around in the gallery by sizing the box from the
  decoded preview once loaded); the dimensions shown in the details panel are wrong.

The other paths already trust the pixels, not the tags: HEIC
(`read_heif_exif`, `img.size`), AVIF and JPEG XL (`UPRIGHT_DISPLAY_SIZE` in
`dimensions.py`), RAW (`raw_size`), video (decoded stream). Only the general pyexiv2
path (JPEG, TIFF, PNG, WebP, …) prefers the tags.

---

## Changes

### 1. Header size first, EXIF tags as fallback

**File:** `packages/py-toolkit/src/ouestcharlie_toolkit/media/photo/photo.py`
(`extract_exif`, the `width`/`height` derivation and the OEC-47 fallback)

For files read through pyexiv2 that are not RAW and not in `UPRIGHT_DISPLAY_SIZE`:
open the file with Pillow (header only, no pixel decode) and take `img.size` as
`width`/`height`. Use the EXIF tags only when Pillow cannot open the file (OSError,
ValueError), as today's fallback in reverse.

Same convention as OEC-47 and
[HLD § Orientation and stored dimensions](../../design/HLD.md#orientation-and-stored-dimensions):
`img.size` is the **stored** (pre-rotation) buffer, which agrees with the EXIF
`Orientation` kept in the sidecar. No axis swap, no `ImageOps.exif_transpose`.

Pillow is already opened on this path when the tags are missing, so the cost is one
header read per photo when they are present. Measure it on a large library index and
note the result here.

### 2. Repairing items already indexed

Existing sidecars keep the stale size: a normal index reuses them, and
`force_extract_exif` rewrites the whole sidecar, which must not drop the user's
descriptions, tags and ratings. Open question for the review:

- **a.** A targeted repair during indexing: for a stored-convention image whose
  sidecar exists, compare the sidecar `width`/`height` with the header size and, when
  they differ, rewrite only those two fields (and the derived `aspect_ratio` in the
  index). Needs a way to run it once per item (e.g. a sidecar `schemaVersion` bump,
  see OEC-64 sidecar change detection), not on every index.
- **b.** Document that `force_extract_exif` is the repair, after checking it keeps the
  user fields; if it does not, fix that first.

### 3. Tests

**File:** `packages/py-toolkit/tests/media/photo/test_photo.py`

- A JPEG whose EXIF `PixelXDimension`/`PixelYDimension` disagree with its pixels
  (written with Pillow + piexif or pyexiv2): `width`/`height` are the pixel size.
- Same with EXIF orientation 6: stored (unswapped) pixel size, orientation 6 kept;
  `displayed_aspect_ratio` gives the portrait ratio.
- A file Pillow cannot open but whose EXIF has dimension tags: the tags are used.
- Existing OEC-47 tests (no dimension tags) still pass.
- If 2a is chosen: an existing sidecar with a stale size is repaired once, and its
  description, tags and rating are kept.

### 4. Documentation

- `design/HLD.md` § Orientation and stored dimensions: the general path reads the
  stored size from the image header; EXIF dimension tags are a fallback only, because
  devices and editors leave them stale.
- Whitebeard LLD (extraction): the same rule, and the repair chosen in section 2.

---

## Verification

- Index a folder holding a 16:9 iPhone JPEG (EXIF 4032 × 3024, pixels 4032 × 2268),
  a rotated phone portrait (orientation 6) and a scan with no EXIF: the sidecars and
  `search_photos` results carry the pixel sizes; an `aspectRatio` filter for
  landscapes ≥ 1.7 finds the 16:9 photo.
- Repair path (section 2) on an already-indexed copy of the same folder: the size is
  fixed, user fields are unchanged.
- `make test REPOS=100` passes.
