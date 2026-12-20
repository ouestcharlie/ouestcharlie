# OEC-81c: Gallery preview — stage, caption chip and Finder-like details panel

#status:draft

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

Parent: [OEC-81](81_galleryLookAndFeel.md), section C ("Details, as in macOS Finder's
Gallery view").
Depends on: [81a](81a_galleryNavigation.md) (toolbar, footer pager, inline height).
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

The plan is therefore to give the stage an **explicit height first**, check it alone,
and only then put the panel next to the photo.

---

## Changes

### 1. Stage with a definite height (land and verify first)

**File:** `PreviewPanel.svelte` (`.viewer`, `.preview-container`, lines ~400–440)

- The stage row gets an explicit height in px, never `height: 100%`:
  - chat card: `INLINE_PREVIEW_MAX` (from 81a, computed from the width);
  - full screen: `calc(100dvh − toolbar − footer − var(--safe-top) − var(--safe-bottom))`
    (`dvh` is safe in full screen only; the safe-area insets come from 81a).
- Inside the row, the photo area is `flex: 1; min-width: 0`, and the `<img>` / `<video>`
  fit with `object-fit: contain` in that box. This differs from the OEC-53 attempt: the
  box is definite here because the row height is explicit, so `object-fit` has
  something to fit into.
- Stage style: 12 px radius, `--color-background-secondary` behind letterboxing.
- Verify (see Verification) before step 2: portrait, landscape and video, chat card and
  full screen, first render and after navigation.

### 2. Caption chip

- Remove the top caption scrim (description, tag pills, filename, date).
- Glass chip at top left showing **only the title**: the description, truncated; the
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

- After step 1 alone: the photo shows on first render and after each navigation, never
  0×0, never clipped, no growing or jumping card.
- Docked: drag and arrow-resize the panel; the photo narrows and widens, its height
  stays; the panel never goes past half the view; the width survives switching to Grid
  and back, entering full screen, and reloading the view; a new search starts at 340.
- Narrow the chat column below 600 px: the panel turns into the Details button and
  overlay; Escape closes the overlay first, then leaves full screen.
- Long tag lists scroll inside the panel with a visible scrollbar.
