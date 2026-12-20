# OEC-81a: Gallery navigation — unified toolbar, fluid grid, single pager

#status:done

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

Parent: [OEC-81](81_galleryLookAndFeel.md). First of five steps; the others build on it.
Not in this step: reverse sort ([81b](81b_galleryReverseSort.md)), details panel and
caption chip ([81c](81c_galleryDetailsPanel.md)), day headings
([81d](81d_galleryDayGrouping.md)), thumbnail strip ([81e](81e_galleryThumbnailStrip.md)).

## Context

The gallery's frame (toolbar, grid, paging) has to change before anything else in
OEC-81 can land: every later step places its controls in the new toolbar or footer.
This step changes the frame only. The paging logic (display pages inside server pages,
[`lib/pagination.js`](../../../ouestcharlie-woof/gallery/src/lib/pagination.js)) stays
as it is; only how it is shown changes.

Earlier layout work broke in the MCP iframe (OEC-53 discarded, OEC-53b): a zero-size
preview, an infinite reflow loop, a clipped last row. The guard rails in
[OEC-81 § Implementation guard rails](81_galleryLookAndFeel.md#implementation-guard-rails)
apply to every change here.

---

## Changes

### 1. Tokens

**File:** `ouestcharlie-woof/gallery/src/global.css`

Align the fallbacks with the MCP Apps spec (`--border-radius-lg/xl` 10/12 px, border
colors 40/30/15 %), and add `--color-ring-primary`, `--color-text-info`,
`--color-background-info` and `--font-text-*`. No visual change inside a host, which
supplies its own values.

### 2. Toolbar

**File:** `ouestcharlie-woof/gallery/src/App.svelte` (template lines 193–233, status
bar lines 264–270)

- One toolbar, no border or separate background: title (query summary) on the left,
  segmented **Grid | Preview** switcher on the right (principle 2 of OEC-81). Two
  `<button aria-pressed>` segments in a `role="group"` labelled "View". Always shown
  (today the toggle hides until something is selected).
- Remove Woof's full-screen button and the `canFullscreen` state. Keep **Escape** to
  leave full screen (`onKeydown`, `toggleFullscreen`).
- Remove the status bar. Its two jobs move:
  - the item count goes to the pager ("1–18 of 260");
  - errors (`status_error*`) show in the footer in place of the pager, with
    `role="status"`, until the next successful load.
- The sort order button is **not** added here (81b), but leave its slot: the switcher
  must stay the rightmost control once 81b adds the button to its left.

### 3. Fluid grid

**File:** `ouestcharlie-woof/gallery/src/components/MediaGrid.svelte`

- CSS grid `repeat(cols, minmax(0, 1fr))`, 2 px gap, square tiles (`aspect-ratio: 1`),
  4 px radius, no side padding (edge to edge). Remove `justify-content: center` and the
  fixed 160 px tile.
- Column count, chat card and full screen alike: `cols = max(3, floor((width + 2) /
  (112 + 2)))` (6 in a 720 px card, 11 at 1280 px). The width is measured once in
  `App.svelte` (`bind:clientWidth`, inside the safe-area insets) and passed down.
  This keeps tiles between 112 px and about 150 px from a 340 px width up, below
  `MAX_TILE` (160 px, asserted in the tests, not a clamp): the 256 px thumbnails are
  never scaled up into visible artifacts.
- Row count: as many rows as fit the stage height, at least 3: `rows = max(3,
  floor((stageHeight + 2) / (tile + 2)))` (`gridRows`). Chat card: 3 rows, more once
  Preview has grown the stage (section 6). Full screen: as many as fit the screen (5
  at 1280 × 800). Spare pixels (less than a row) stay between grid and footer.
  `displayPageSize = cols × rows`. (Replaces the first design, tiles sized from the
  height in full screen with exactly 3 rows: about 220 px tiles at 1280 × 800, fewer
  thumbnails, visibly upscaled.)
- The math is a pure module, `lib/layout.js`, tested on its own.
- Thumbnail sprite: today the AVIF grid is placed with pixel offsets from
  `DISPLAY_SIZE` (lines 122–134). With fluid tiles, use percentages instead:
  `width: cols×100%`, `margin-left: −col×100%`, `margin-top: −row×100%`. Percent
  margins are relative to the tile **width**, which equals its height (square tile),
  so the vertical offset stays right.
- Tiles become `<button>` (drop the `svelte-ignore` on line 109), with the date-based
  `aria-label` that `tileDescription` already builds; `alt=""` on the sprite `<img>`;
  `:focus-visible` ring inset 3 px from `--color-ring-primary`.
- Video badge: duration on a flat 62 % dark fill (no `backdrop-filter`, decision 4).

### 4. Single pager

**Files:** `MediaGrid.svelte` (nav bars lines 100–104 and 151–155), `App.svelte`,
`lib/pagination.js`

- Remove the top nav bar. One footer pager, centered: 44 px round Previous button,
  position label, 44 px round Next button, stroke SVG chevrons with `aria-label`.
- Label "1–18 of 260": first = items before this server page + `localPage ×
  displayPageSize` + 1; last = min(first + displayPageSize − 1, items before + loaded
  matches). Add `itemOffset(pageMap, serverPage)` to `lib/pagination.js` for "items
  before this server page".
- `aria-live="polite"` on the label.
- Single display page: the pager keeps its space but is hidden (`visibility: hidden`),
  as today, so the height does not change.
- `prevPage` / `nextPage` keep their logic. Add a test for the server-page crossing:
  after `await onFetchServerPage(serverPage − 1)`, `onPageSelect(matches.length − 1)`
  must read the **new** page's length.

### 5. Preview navigation

**File:** `ouestcharlie-woof/gallery/src/components/PreviewPanel.svelte` (overlay arrows
lines 162–163)

- Remove the `‹ ›` overlay bands. Preview uses the same footer pager, stepping one
  item: label "3 of 260" (absolute position = `itemOffset` + `selectedIndex` + 1), the
  same buttons, `aria-label` "Previous photo" / "Next photo".
- Cross server pages the way the grid does: at the last item of a server page, Next
  fetches the next server page and selects its first item; at the first item, Previous
  fetches the previous page and selects its last item. Today Preview stops at the end
  of the loaded server page.
- Arrow keys keep working (same functions).
- The caption scrim, `ⓘ` toggle and details overlay stay as they are until 81c.

### 6. Inline height

**File:** `ouestcharlie-woof/gallery/src/App.svelte` (constants lines 46–52, effect
lines 53–60)

- Replace the fixed 664 px with a computed height: `toolbar + stage + footer`.
  Toolbar and footer heights are constants of the new design (64 px each), not
  measured.
- Stage (`inlineStageHeight`): starts at the 3 grid rows, `3 × tile + 2 × gap`, and
  grows to fit the tallest item shown in Preview so far (stage width ÷ the item's
  displayed aspect ratio), up to twice the rows height. It never shrinks while the same search
  result is shown, so the footer pager stays under the pointer while stepping through
  items of different shapes; Grid fills the grown stage with more rows (section 3). A
  new search result starts again from the rows height.
- Preview gets the stage size as explicit px (`stageWidth`, `stageHeight`; in full
  screen what the viewport leaves, no `dvh`). The item box is the largest of its
  displayed aspect ratio that fits (`fitBox`). The displayed ratio comes from `width`,
  `height` and the EXIF `orientation`: 5–8 swap the axes (a phone portrait is often
  stored landscape with orientation 6).
- Notify the host only when the rounded value changes. The height depends on the width
  and on item dimensions, and the host sets the width, so there is no feedback loop.
  Never derive it from `dvh` or from a measured content height.
- Add the top and bottom safe-area insets (section 7) to the reported height.

### 7. Safe area

**Files:** `ouestcharlie-woof/gallery/src/lib/mcpSession.svelte.js`, `App.svelte`

The MCP Apps guidelines ("Mobile guidelines › Host context for layout › Safe areas")
say safe areas are not mobile-only: render the interactive part of the app inside
`hostContext.safeAreaInsets` (`top`, `right`, `bottom`, `left`, in px), applied as
padding on the root container. On web and desktop the chat composer can overlay the
bottom of an inline app, so no control may sit flush against an edge. Woof ignores the
insets today.

- `mcpSession` reads `safeAreaInsets` from `getHostContext()` after `connect()` and from
  every `onhostcontextchanged`, and passes them to `App` through a new `onSafeArea`
  callback. Missing insets count as 0 (direct HTTP access, hosts that do not send
  them).
- `App` sets them as `--safe-top/right/bottom/left` on `.app`, used as its padding.
  Toolbar, grid and footer all sit inside that padding.
- The grid's width is measured **inside** the padding, so the column count and the tile
  size already account for the left and right insets. The grid stays edge to edge
  within the safe area (principle 3); when the host sends zero or no insets, nothing
  changes visually. Log the insets each host actually sends during verification.
- The footer pager keeps its own vertical padding (the 44 px buttons in a 64 px footer)
  on top of the bottom inset, so it is never flush with the bottom edge.
- Lay out by the container's size, not the display mode: hosts that open the app in a
  side panel report `fullscreen` there too (guidelines, "Side panel"). The full-screen
  row count (section 3) uses the measured view height minus the insets.

### 8. Localization

**Files:** `ouestcharlie-woof/gallery/messages/*.json`

New keys: page range ("{first}–{last} of {total}"), item position ("{n} of {total}"),
"View", "Grid", "Preview", "Previous page", "Next page", "Previous photo", "Next photo".
Remove the full-screen and Previous/Next text keys that are no longer used.

### 9. Tests

- `layout.test.js`: column count for widths 320, 600, 720, 1000; tile size between
  112 and 160 px for every width from 340 to 4000 px; row count in full screen and in
  a grown stage; inline stage growth and cap; `fitBox`; displayed aspect ratio for
  EXIF orientations.
- `MediaGrid.test.js`: tiles are buttons with date labels; one pager; range label
  across server pages; more rows in a taller stage; pager hidden but present for a
  single page.
- `pagination.test.js`: `itemOffset` for single and chained page maps.
- `App.test.js`: no full-screen button; switcher `aria-pressed`; no status bar; an
  error shows in the footer; Escape still calls `requestDisplayMode`; insets from the
  host context become the root padding and are added to the reported height.
- `mcpSession.test.js`: `onSafeArea` called on connect and on context changes, with
  zeros when the host sends none.
- `PreviewPanel.test.js`: no overlay arrows; Next at the last item of a server page
  asks for the next server page; fixed stage height; a rotated phone portrait is boxed
  as a portrait.
- `App.test.js` (height): a portrait in Preview grows the reported height, a
  following landscape or a switch to Grid does not shrink it.

### 10. Documentation

`ouestcharlie-woof/doc/design/woof_LLD.md`: gallery layout (toolbar, footer pager,
fluid grid, row count, inline height and stage growth).

---

## Verification

Manual, in each of: Claude Desktop chat, Claude Desktop full screen, VS Code GitHub
Copilot chat. Light and dark. One result smaller than a page, one of 2–3 display
pages, one larger than a Wally server page (500 items) to cross server pages.

- No full-screen button from Woof; the host's still works; Escape leaves full screen.
- Grid fills the width with no side margins; tiles sharp (no upscaling artifacts);
  3 rows in the chat card, more in full screen and once Preview has grown the card; no
  scrollbar inside the card; card height follows the chat width without jumping while
  paging.
- Preview: stepping through portraits, landscapes and rotated phone photos never moves
  the footer pager up; the card only grows.
- Pager range is right on the first, a middle, the last and a cross-server page.
- Preview: the footer pager steps across a server page boundary in both directions;
  the position is absolute.
- Preview of a portrait, a landscape and a video photo still renders at once (no 0×0,
  no clipping) in chat and full screen.
- `npm test` in `gallery/` passes.
