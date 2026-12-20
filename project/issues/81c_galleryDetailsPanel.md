# OEC-81c: Gallery preview — stage, caption chip and Finder-like details panel

#status:draft

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

Parent: [OEC-81](81_galleryLookAndFeel.md), section C ("Details, as in macOS Finder's
Gallery view").
Depends on: [81a](81a_galleryNavigation.md) (toolbar, footer pager, inline height, stage).
Independent of 81b, 81d and 81e.

## Context

Today the details are a dark overlay over the right part of the photo, toggled by an
`ⓘ` button, and a bottom sheet below 600 px
([`PreviewPanel.svelte`](../../../ouestcharlie-woof/gallery/src/components/PreviewPanel.svelte)).
OEC-81 replaces it with a docked, resizable panel at 600 px and above, and a full-stage
overlay below.

This is the riskiest layout change of OEC-81: the photo area changes width while the
panel is resized. The preview sizing has broken before (OEC-53: 0×0 preview; OEC-53b:
reflow loop with `dvh` in the chat card). OEC-53b found that the preview container only
gets its size **bottom-up**, from `width: 100%` + `aspect-ratio`, because the
`height: 100%` chain is indefinite in the MCP iframe.

81a has since given the stage an **explicit height** in px, with the photo box fitted
inside it from the item's displayed shape. 81c keeps that height and only narrows the
photo area to make room for the panel.

---

## Changes

### 1. Stage: keep 81a's definite height, narrow the photo area

81a already gives the stage (`.viewer`) an explicit height in px, computed in JS
(`App.svelte` → `PreviewPanel` props `stageWidth`, `stageHeight`; math in
`lib/layout.js`), never `height: 100%` and never `dvh`:

- chat card: `inlineStageHeight`: the grid rows height, grown to fit the tallest item
  shown in Preview so far (up to 2× the rows height), never shrinking while the same
  search result is shown, so the footer pager stays under the pointer;
- full screen: the viewport height minus toolbar, footer and the safe-area insets.

Inside the stage, the photo box is `fitBox(width, stageHeight, ratio)`: the largest box
of the shape of the picture on screen, centered. `ratio` is the decoded picture's
(`naturalWidth`/`naturalHeight`, `videoWidth`/`videoHeight`) once loaded, the item's
metadata (`displayedAspectRatio`, EXIF orientation applied) before; metadata can be
stale (see [OEC-82](82_imageDimensionsFromHeader.md)). The `<img>` / `<video>` fill it
with `object-fit: contain`. The box is the photo, so there
is no letterboxing and the caption chip (section 2) sits at the photo's top left.

Changes for the panel:

- **File:** `PreviewPanel.svelte` (`.viewer`, `.preview-container`).
- The stage becomes the row `[photo area | separator | panel]` (section 4); in narrow
  mode (section 5) the photo area is the whole stage.
- The photo area width is computed, not measured: `stageWidth − panel width −
  separator` when docked, `stageWidth` otherwise. `fitBox` gets that width, so the
  photo narrows and widens with the panel.
- The stage height does **not** depend on the panel: resizing the panel, or crossing
  the 600 px breakpoint, never changes the card height. The inline growth keeps using
  the full width.
- Photo box: 12 px radius (today 4 px).
- Keep the 81a tests (stage height, fitted box, rotated portrait) passing; add one for
  the docked photo width.

### 2. Caption chip

- Remove the top caption scrim (description, tag pills, filename, date).
- Glass chip at the top left corner **of the displayed photo** (not of the stage), as
  the caption is today, showing **only the title**: the description, truncated; the
  date when there is no description. Dark glass `rgba(20,20,19,.62)` with
  `backdrop-filter: blur(20px) saturate(1.6)`, 0.5 px light border, 10 px radius, white
  text at 12 px minimum.

### 3. Width mode

- `narrow` = view width < 600 px, from the width measured in `App.svelte`
  (`bind:clientWidth`, also used by 81a), passed down as a prop.
- Remove the `@media (max-width: 600px)` block (line ~642): one source of truth for the
  breakpoint, and 600 px itself is "wide", as in the current implementation's intent.

### 4. Docked panel (width ≥ 600 px)

- Row: `[photo area | separator | panel]`. The panel is always visible, the same height
  as the stage, on host tokens (`--color-background-primary`, 0.5 px border, 12 px
  radius). No `ⓘ`, no Details button, no close button in this mode.
- Width: default 340 px, clamped to 240 … min(560, view width ÷ 2).
- Separator: `role="separator"`, `aria-orientation="vertical"`, `aria-valuenow`,
  `aria-valuemin`, `aria-valuemax`, `aria-label` "Resize details"; focusable; Left /
  Right arrows change the width by 16 px; dragging with pointer capture
  (`setPointerCapture`), so the drag survives leaving the handle.
- Only the photo area's width changes; the stage height does not.
- Width remembered in `sessionStorage` under `woof.detailsWidth.<sessionId>`, where
  `sessionId` is the id received from `browse_gallery` (not the derived id 81b creates
  when reversing). Reads and writes in `try/catch`: when the iframe refuses storage, the
  width is kept in memory only. Re-clamped on load and when the view width changes.
- Sections titled: Information, Camera, Location.

### 5. Overlay (width < 600 px)

- Glass Details button, 44 px, top right of the photo, with the new "panel" icon
  (rectangle with a vertical line on its right side), `aria-expanded`.
- The overlay covers the whole stage, dark glass `rgba(20,20,19,.8)` + blur, with a
  44 px close button at its top right.
- Escape closes the overlay **and stops there** (`stopPropagation`): today Escape also
  leaves full screen (`App.svelte onKeydown`); with the overlay open, the first Escape
  only closes it.
- Focus moves to the close button on open and back to the Details button on close.
- Sections not titled, separated by a thin line.

### 6. Panel content (both modes)

- The title is not repeated (it is on the chip): remove the description from the panel.
- Section order:
  1. Information: rating (`aria-label="Rated 4 out of 5"`), tags as hierarchical chips
     (`groupTagPaths`, ancestors muted, leaf emphasized), date, file name, folder
     (partition), dimensions; duration for a video.
     Dimensions are shown **as displayed**: `width` and `height` are the stored (sensor)
     dimensions, so for EXIF `orientation` 5–8 they are swapped (a phone portrait stored
     as 4000 × 3000 with orientation 6 shows 3000 × 4000). Same rule as
     `displayedAspectRatio` in `lib/layout.js`; fix `formatDimensions` in
     `lib/format.js` with unit tests for orientations 1, 3, 5–8 and none.
  2. Camera: model + lens line, then ISO / aperture / shutter / focal cells in
     `grid-template-columns: repeat(auto-fill, minmax(64px, 1fr))`, so they wrap. For a
     video: codec, audio and the playability warning (as OEC-39b), no photo cells.
  3. Location: map placeholder + coordinates (`formatGps`).
- Scrolls inside itself when taller than the stage; scrollbar always visible:
  `overflow-y: scroll; scrollbar-width: thin` plus `::-webkit-scrollbar` styles for
  Chromium-based hosts.

### 7. Localization

"Details", "Close details", "Resize details", "Information", "Camera", "Location",
"Rated {n} out of 5" in `gallery/messages/*.json`; remove unused caption keys.

### 8. Tests

`PreviewPanel.test.js` (and `PreviewPanel.i18n.test.js`):

- `narrow` false: panel present, no Details button, separator with ARIA values; arrows
  change the width within the clamp; the width is saved and read back per session id;
  storage throwing still works in memory.
- `narrow` true: Details button opens the overlay; close button and Escape close it;
  Escape does not reach the full-screen handler; focus moves as specified.
- Section order; no description in the panel; the chip shows the description, or the
  date without one.
- The container keeps a non-empty size style (guard kept from OEC-53b).

### 9. Documentation

`ouestcharlie-woof/doc/design/woof_LLD.md`: preview layout, breakpoint, storage key;
`woof_LLD_rationale.md`: why the stage has an explicit height.

---

## Verification

Claude Desktop chat, Claude Desktop full screen, VS Code GitHub Copilot chat; light and
dark; a portrait, a landscape, a panorama and a video.

- Stage: the photo shows on first render and after each navigation, never 0×0, never
  clipped; the card does not shrink or jump while stepping through portraits,
  landscapes and rotated phone photos, with the panel docked or not.
- Docked: drag and arrow-resize the panel; the photo narrows and widens, its height
  stays; the panel never goes past half the view; the width survives switching to Grid
  and back, entering full screen, and reloading the view; a new search starts at 340.
- Narrow the chat column below 600 px: the panel turns into the Details button and
  overlay; Escape closes the overlay first, then leaves full screen.
- Long tag lists scroll inside the panel with a visible scrollbar.
