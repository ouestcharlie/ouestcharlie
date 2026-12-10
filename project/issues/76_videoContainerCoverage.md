# OEC-76: Video container coverage beyond MOV/MP4 (M4V first, then a tiered plan)

#status:draft

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

## Context

`VIDEO_SUFFIXES` (`packages/py-toolkit/src/ouestcharlie_toolkit/media/suffixes.py`)
holds only `.mov` and `.mp4`, as OEC-39 scoped V1. Any other video file in a
library is silently skipped at indexing: it never appears in search results or
in the gallery.

The trigger is `.m4v`, which shows up in Apple-centric libraries. It is not what
an iPhone camera records (the Camera app writes `.MOV`), but it comes from
Apple's export and conversion paths: iTunes / Apple TV purchases and rentals,
iMovie and older Photos/QuickTime exports, and tools such as HandBrake, which
uses `.m4v` as its default output extension. It is the cheapest gap to close,
because an M4V file is the same ISO-BMFF container as MP4.

This issue surveys the other common video extensions found in personal
libraries, groups them by how much work each needs, and proposes doing them in
that order. AVI and legacy codecs inside MOV/MP4 are already covered by OEC-57,
whose transcode pipeline several tiers below reuse.

The constraint that drives the tiers is that **the video pipeline assumes
ISO-BMFF**: `read_moov_atom()` (`media/video/mp4.py`) is used for the identity
hash (`Video.create_identity`), for metadata extraction and for the display
rotation (`display_rotation`). It raises `ValueError` on any file without a
`moov` atom. So adding a non-ISO-BMFF suffix to `VIDEO_SUFFIXES` is not enough:
those containers need their own header extractor.

---

## Research summary

### M4V

- Apple's variant of MP4: same ISO-BMFF box structure, same codecs in practice
  (H.264, sometimes HEVC, AAC audio, optionally AC-3 and chapter/subtitle
  tracks). Without DRM, renaming `.m4v` to `.mp4` plays fine.
- Identified by the `ftyp` major brand `M4V ` (also `M4VH`, `M4VP` for older
  Apple TV / iPhone profiles). To be confirmed on sample files: secondary
  sources only.
- **FairPlay DRM**: store-bought (iTunes) M4V files can be encrypted. Such files
  still open in PyAV (the container parses, the codec name is reported) but no
  frame can be decoded and no browser can play them. In the container they show
  up as an encrypted sample entry (`drmi`/`encv` instead of `avc1`) with a `sinf`
  protection box. Personal libraries rarely hold these, but the indexer must
  not crash on them.
- **MIME type**: Apple's `video/x-m4v` is non-standard. Firefox long refused to
  play media served with it (fixed in Firefox 55, but `video/mp4` remains the
  reliable choice). Serve `.m4v` as `video/mp4`.

### Other extensions, by origin

| Extension | Container | Typical source | Typical codecs | Browser playback of the original |
|---|---|---|---|---|
| `.m4v` | ISO-BMFF | Apple exports, iTunes, HandBrake | H.264 / HEVC + AAC | Yes (as `video/mp4`), unless DRM |
| `.3gp`, `.3g2` | ISO-BMFF (3GPP / 3GPP2) | Pre-smartphone and early Android phones | H.263, MPEG-4 Part 2, sometimes H.264; AMR-NB/AAC audio | Mostly no: H.263 and AMR are not decoded by desktop browsers |
| `.mts`, `.m2ts` | MPEG-2 Transport Stream (BDAV) | AVCHD camcorders (Sony, Panasonic, Canon), inside `PRIVATE/AVCHD/BDMV/STREAM/` | H.264 + AC-3 or LPCM | No: browsers do not open raw transport streams |
| `.mod`, `.tod` | MPEG-2 Program Stream | Older JVC / Panasonic SD camcorders | MPEG-2 + AC-3 / MP2 | No |
| `.mpg`, `.mpeg`, `.vob` | MPEG-1/2 Program Stream | Old digital cameras, DVD rips | MPEG-1/2 + MP2 / AC-3 | No |
| `.webm` | Matroska subset | Browser and screen recorders, downloads | VP8 / VP9 / AV1 + Opus / Vorbis | Yes in Chromium and Firefox; Safari partly |
| `.mkv` | Matroska | Screen recorders (OBS default), rips, downloads | Anything (often H.264 / HEVC) | Partly: Chromium often plays H.264-in-MKV, not a guarantee |
| `.wmv`, `.asf` | ASF | Older Windows cameras and software | WMV7–9 / VC-1 + WMA | No |
| `.flv` | Flash Video | Old web downloads | H.263 (Sorenson) / H.264 | No |
| `.dv` | Raw DV | MiniDV camcorder captures | DV | No |
| `.avi` | RIFF AVI | Older compact cameras | MJPEG, MPEG-4 Part 2 | No (covered by OEC-57) |

### Companion files that must *not* be indexed as videos

Action and drone cameras write low-resolution proxies next to each clip. They
duplicate the main video and would double every clip in the gallery:

- GoPro: `.lrv` (low-res MP4 proxy) and `.thm` (JPEG thumbnail).
- DJI: `.lrf` (low-res MP4 proxy).
- Insta360: `.insv` / `.lrv` (dual-fisheye 360° originals and proxy): needs
  stitching, out of scope.

These stay out of `VIDEO_SUFFIXES` on purpose. The decision is written down in
`suffixes.py` so nobody "fixes" it later.

---

## Changes

### Tier 1 — ISO-BMFF siblings: `.m4v` (this issue's main deliverable)

**File:** `packages/py-toolkit/src/ouestcharlie_toolkit/media/suffixes.py`

Add `.m4v` to `VIDEO_SUFFIXES`. `read_moov_atom`, `display_rotation`, the
identity hash and PyAV metadata extraction all work unchanged.

**File:** `packages/wally/src/wally/http_server.py` (`_VIDEO_CONTENT_TYPES`)

Add `".m4v": b"video/mp4"`, not `video/x-m4v` (see the research summary).

**File:** `packages/py-toolkit/src/ouestcharlie_toolkit/media/video/video.py`

Handle DRM-protected files: detect the protection (an `encv`/`drmi` sample entry
or a `sinf` box in the `moov` already read for the identity hash, or simply the
cover-frame decode failing) and index the file as an unplayable video rather
than failing the whole partition. This uses the same `video_playable: false`
state OEC-57 §3b introduces. If OEC-57 has not landed by then, skip the file
with a logged warning instead.

**Woof skills** (`ouestcharlie-woof/plugins/woof-photo-workflows/skills/*/scripts/media_ext.py`
and the hardcoded `(".mp4", ".mov")` check in each `sort_photos.py`): add
`.m4v` so the sorting skills move M4V files along with the photos of the same
day. Better still, have the skill scripts use one shared list instead of
repeating it.

### Tier 2 — `.3gp` / `.3g2` (ISO-BMFF, legacy codecs)

Same container work as M4V (suffix + `video/3gpp` / `video/3gpp2` content
types), so indexing and thumbnails come almost for free. Playback, though,
depends on OEC-57: H.263 / MPEG-4 Part 2 video and AMR audio fall into its
"transcode" list. Until then, OEC-57 §5's playability warning covers them.
Confirm that PyAV's wheel ships an AMR-NB decoder, otherwise audio is dropped
(OEC-57 §3b fallback).

### Tier 3 — Non-ISO-BMFF containers (`.mts`/`.m2ts`, `.webm`, `.mkv`, MPEG-PS, `.wmv`, `.flv`, `.dv`)

These need a refactor before any suffix is added: the identity hash, metadata
and rotation must stop assuming a `moov` atom.

1. **Container-specific header extractor.** Replace the direct
   `read_moov_atom()` calls in `Video` with a dispatch on the container
   (by suffix, or by sniffing the first bytes):
   - ISO-BMFF → `moov` atom (unchanged).
   - Matroska / WebM → the EBML header plus the `Segment Info` and `Tracks`
     elements (small, at the start of the file).
   - MPEG-TS / MPEG-PS / others → a bounded prefix of the file (e.g. the first
     1 MiB), hashed together with the cover frame as today. Weaker than the
     `moov` hash but stable, which is what the identity needs.
   - Rotation: ISO-BMFF only. Others return 0 (Matroska has no standard rotation
     field; camcorder streams are not rotated).
2. **Capture time.** `timing.py` reads the container `creation_time` tag.
   AVCHD `.mts` files usually lack it: the recording date lives in the H.264
   stream's `MDPM` SEI user data, which PyAV does not expose. First version:
   fall back to the existing filename-time / file-mtime path, and record the
   MDPM parsing as an open point.
3. **Playback**, by container:
   - `.webm`: original file served as `video/webm`. Chromium and Firefox play
     it. The OEC-57 codec list already treats VP8/VP9/AV1 as playable.
   - `.mts`/`.m2ts`: the video is usually H.264, so a **remux** to MP4 (stream
     copy, no re-encode, only the audio re-encoded from AC-3/LPCM to AAC) is
     enough. That is much cheaper than OEC-57's full transcode. Add it as a
     "remux" mode next to "transcode" in OEC-57's pipeline.
   - `.mkv`: remux to MP4 when the codec is browser-playable (H.264, HEVC,
     VP9, AV1), transcode otherwise. Do not rely on Chromium's undocumented
     MKV support.
   - MPEG-PS (`.mpg`, `.mpeg`, `.vob`, `.mod`, `.tod`), `.wmv`/`.asf`, `.flv`,
     `.dv`: always transcode (OEC-57).

Suggested order inside tier 3: `.mts`/`.m2ts` (camcorder footage is real
personal-library content), then `.webm`/`.mkv`, then the long tail.

### Not in scope

- Proxies and companions (`.lrv`, `.lrf`, `.thm`) — excluded on purpose, see above.
- 360° originals (`.insv`) — need stitching.
- Reading AVCHD's folder metadata (`BDMV/PLAYLIST/*.mpls`, `CLIPINF/*.clpi`):
  each `.mts` is indexed as a standalone file. Clips split by the camcorder's
  file-size limit stay separate entries.
- DRM removal — protected M4V files stay unplayable.

### Tests

**File:** `packages/py-toolkit/tests/`

- Tier 1: an M4V fixture (an MP4 synthesized with PyAV and written with the
  `M4V ` brand) indexes as a video with the same `video_codec`, duration and
  stable `content_hash` as its `.mp4` twin.
- Tier 1: a fixture with an `encv` sample entry (encryption simulated, no real
  DRM) indexes as unplayable and does not abort the partition.
- Wally: `.m4v` is served with `Content-Type: video/mp4` and range support.
- Tier 2/3, when implemented: one synthesized fixture per container (PyAV can
  write 3GP, MPEG-TS, Matroska/WebM, MPEG-PS), checking metadata, cover frame,
  identity-hash stability, and the playback mode chosen (original / remux /
  transcode).
- `suffixes.py`: `.lrv`, `.lrf`, `.thm` are not in `VIDEO_SUFFIXES`.

### Documentation

- `HLD.md`: the supported-container list and the original / remux / transcode
  playback rule.
- `project/OpenPoints.md`: AVCHD MDPM capture time; MKV playback without remux.
- User-facing docs / README: list the supported video extensions.

---

## Open questions

- Should tier 1 also cover `.3gp`/`.3g2` right away (indexing only, with a
  warning until OEC-57 brings playback), since the container work is identical?
- Remux and transcode outputs: same storage and cache policy as OEC-57's
  renditions (its "When"/"Where" questions), or remux done live, since it is
  cheap enough to stream on request?
- Sniff the container from the first bytes rather than trusting the suffix?
  A renamed file (`.mp4` that is really MPEG-TS) would then index correctly
  instead of failing in `read_moov_atom`.

---

## Verification

- Index a folder holding `.m4v` exports: the files appear with
  `media_type: "video"`, a cover-frame thumbnail, and play in the gallery.
- Re-index: `content_hash` stays the same for unchanged M4V files.
- A DRM-protected M4V is listed but shown as not playable, and the rest of the
  partition indexes normally.
- GoPro/DJI folders: `.lrv`/`.lrf` proxies do not show up as duplicate clips.
- Tier 3, when implemented: an AVCHD `.mts` clip plays in Claude Desktop via the
  remuxed MP4, with seeking.

## Sources

- [M4V — Wikipedia](https://en.wikipedia.org/wiki/M4V)
- [M4V format and M4V vs MP4 — Cloudinary](https://cloudinary.com/guides/video-formats/m4v-format-how-it-works-and-m4v-vs-mp4)
- [What is an M4V file — FileFormat.com](https://docs.fileformat.com/video/m4v)
- [Mozilla bug 875573 — `video/x-m4v` MIME type](https://bugzilla.mozilla.org/show_bug.cgi?id=875573)
- [Mozilla bug 1357484 — m4v major brand support (Firefox 55)](https://bugzilla.mozilla.org/show_bug.cgi?id=1357484)
- [Media container formats — MDN](https://developer.mozilla.org/docs/Web/Media/Formats/Containers)
- [Comparison of video container formats — Wikipedia](https://www.wikipedia.com/wiki/Comparison_of_container_formats)
