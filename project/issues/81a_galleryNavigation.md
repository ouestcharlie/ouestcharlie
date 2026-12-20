# OEC-81a: Gallery navigation — unified toolbar, fluid grid, single pager

#status:draft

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
- Column count, chat card: `cols = max(3, floor((width + 2) / (112 + 2)))` (6 in a
  720 px card). The width comes from `bind:clientWidth`, as today.
- Column count, full screen: tile size from the height, `(availableHeight − 2 × 2) / 3`,
  then `cols = ceil((width + 2) / (tile + 2))`. `ceil`, not `floor`: tiles come out a
  little smaller than a third of the height, so the 3 rows never overflow; spare
  pixels stay between grid and footer.
- Still exactly 3 rows: `displayPageSize = cols × 3`, as today.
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

- Replace the fixed 664 px with a height computed from the **width**:
  `toolbar + 3 × tile + 2 × gap + footer`, tile = `(width − (cols − 1) × gap) / cols`.
  Toolbar and footer heights are constants of the new design (64 px each), not
  measured.
- `INLINE_PREVIEW_MAX` = that height − toolbar − footer (Preview now has the footer
  too), passed to `PreviewPanel` as today.
- Notify the host only when the rounded value changes. Height depends on width only,
  and the host sets the width, so there is no feedback loop. Never derive it from
  `dvh` or from a measured content height.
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
  tile sizing (section 3) uses the measured view height minus the insets.

### 8. Localization

**Files:** `ouestcharlie-woof/gallery/messages/*.json`

New keys: page range ("{first}–{last} of {total}"), item position ("{n} of {total}"),
"View", "Grid", "Preview", "Previous page", "Next page", "Previous photo", "Next photo".
Remove the full-screen and Previous/Next text keys that are no longer used.

### 9. Tests

- `MediaGrid.test.js`: tiles are buttons with date labels; one pager; range label
  across server pages; column count for chat-card widths (320, 600, 720, 1000); pager
  hidden but present for a single page.
- `pagination.test.js`: `itemOffset` for single and chained page maps.
- `App.test.js`: no full-screen button; switcher `aria-pressed`; no status bar; an
  error shows in the footer; Escape still calls `requestDisplayMode`; insets from the
  host context become the root padding and are added to the reported height.
- `mcpSession.test.js`: `onSafeArea` called on connect and on context changes, with
  zeros when the host sends none.
- `PreviewPanel.test.js`: no overlay arrows; Next at the last item of a server page
  asks for the next server page.

### 10. Documentation

`ouestcharlie-woof/doc/design/woof_LLD.md`: gallery layout (toolbar, footer pager,
fluid grid, inline height formula).

---

## Verification

Manual, in each of: Claude Desktop chat, Claude Desktop full screen, VS Code GitHub
Copilot chat. Light and dark. One result smaller than a page, one of 2–3 display
pages, one larger than a Wally server page (500 items) to cross server pages.

- No full-screen button from Woof; the host's still works; Escape leaves full screen.
- Grid fills the width with no side margins; exactly 3 rows; no scrollbar inside the
  card; card height follows the chat width without jumping while paging.
- Pager range is right on the first, a middle, the last and a cross-server page.
- Preview: the footer pager steps across a server page boundary in both directions;
  the position is absolute.
- Preview of a portrait, a landscape and a video photo still renders at once (no 0×0,
  no clipping) in chat and full screen.
- `npm test` in `gallery/` passes.
