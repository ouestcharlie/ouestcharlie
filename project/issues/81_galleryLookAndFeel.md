# OEC-81: Gallery look and feel — macOS 27 inspiration within MCP Apps guidelines

#status:ongoing

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

## Goal

Make the Woof gallery look like a native photo app, taking cues from macOS 27 (Liquid
Glass controls, a single unified toolbar, nested rounded corners, photos grouped by day).
It must stay inside the
[MCP Apps design guidelines](https://claude.com/docs/connectors/building/mcp-apps/design-guidelines),
accessibility included. Where the two conflict, the guidelines win.

Mock-ups (design canvas; A and C are clickable, B is design thinking only, D is future
work):
https://claude.ai/artifact/1yH5UiwdWPJiHWPVLs397t
Mock-up source (one `.dc.html` file per board, plus `canvas.json` for the layout):
[oec-mockups/81_galleryLookAndFeel/](oec-mockups/81_galleryLookAndFeel/). These files
render only inside the Design canvas artifact. They are not standalone pages.

This issue is the place to iterate: comment per section, tick or strike decisions under
[Decisions](#decisions). Implementation is split into
[sub-issues](#implementation-sub-issues).

## Context

### Current gallery (`ouestcharlie-woof/gallery/src`)

- `App.svelte`: header bar (query summary + view toggle + full-screen button), the grid
  or preview view, and a status bar. The full-screen button duplicates the one the host
  already draws in its own title bar above the view (seen in Claude Desktop chat and in
  VS Code GitHub Copilot chat). Each bar has its own background and border. The
  inline height is fixed at 664 px (`INLINE_GALLERY_HEIGHT`), whatever the content.
- `components/MediaGrid.svelte`: fixed 160×160 px tiles, centered with
  `justify-content: center`, so unused space appears on both sides. 3 rows a page,
  with a Previous/Next nav bar **both above and below** the grid.
- `components/PreviewPanel.svelte`: image with a top caption scrim, `‹ ›` overlay arrows
  as 40 %-height bands, an `ⓘ` toggle, and a dark translucent details overlay that covers
  the right of the image (it becomes a bottom sheet under 600 px).
- `global.css`: fallback tokens for use outside a host.

### Guideline constraints that shape the design

| Area | Rule |
|---|---|
| Inline card | Height fits content, no scrolling inside it, at most 2 actions at the bottom, 4–5 data points, no menus or pop-ups |
| Full screen | No floating panels: use collapsible sidebars, tabs or pagination. The host draws its own close button. The guidelines also say the app supplies its own full-screen button, but on desktop the host already shows one above the view, so Woof relies on the host's (principle 0) |
| Layout | Full width, fluid from 320 px, no wasted side margins, respect `safeAreaInsets` |
| Color | Host tokens for all structure (backgrounds, text, borders, icons). Brand color only for accents. Light and dark both required |
| Type | Three sizes (heading, body, caption), two weights |
| Radius | Host scale only: 4 / 6 / 8 / 10 / 12 / full |
| Touch | 44 × 44 pt minimum targets |
| Loading | Skeletons, not spinners, inline |
| Accessibility | WCAG AA contrast, keyboard navigation, text alternatives, tested with assistive tech |

## Proposal

### Shared principles (all boards)

0. **Host chrome is not part of Woof.** The host draws a title bar above the view: tool
   and server name ("Browse Gallery · OuEstCharlie Woof"), an info icon, and on the
   right its own actions, including the **full-screen / expand trigger** (Claude Desktop
   also shows report and view-source icons; VS Code shows only the expand icon). In full
   screen the host's header holds the way back to the conversation. Woof therefore
   draws **no full-screen button** of its own, on any host. A host that shows no
   trigger most likely does not support full screen or a side panel at all (as VS Code
   GitHub Copilot chat at first), so a Woof button would have nothing to switch to.
   The boards show this host bar with a dashed outline to mark it as the host's, not
   Woof's.
1. **View and container are independent**, as in the current design. The **view**
   (Grid or Preview) is chosen with Woof's switcher; the **container** (chat card or
   full screen) is chosen with the host's trigger. Every view works in both containers,
   and changing one keeps the other: entering full screen from Preview stays in Preview
   on the same item, and the switcher never changes the container.
2. **One unified toolbar, same layout in every view and container.** No header, nav or
   status bars with borders. The title (query summary, 16 px semibold) is always on the
   **left**, with no caption line under it: the session holds no photo/video split or
   date range, and the total count already shows in the pager at the bottom. The
   segmented **Grid | Preview** switcher is always the **rightmost** control, so it
   never moves when the view changes. Just to its left sits the **sort order** button
   when it applies (see below); nothing else goes in the toolbar. The Details control
   is not in the toolbar: it stays on the photo, as today (section C).
   Switcher style, as in macOS toolbars: a light capsule (`--color-background-primary`,
   0.5 px `--color-border-secondary`, hairline shadow) holding icon-only segments split
   by a thin divider; the selected segment gets a **darker pill-shaped fill**, close to
   an ellipse (`--color-border-tertiary`-like tint, about 38 × 28 px inside a 48 × 40 px
   hit area), and a darker icon (`--color-text-primary` vs `--color-text-secondary`).
   Selection is also exposed with `aria-pressed`, not by the fill alone.
   **Sort order button**, left of the switcher, in the same capsule style (host
   background, 0.5 px border, hairline shadow, 40 px high):
   - **Shown only when the order can be reversed**: the gallery shows a single
     `search_photos` session. Results merged from several searches have no single
     order, so the button is hidden. The session sent to the gallery gains a `sort`
     field (`by`, `order`, `reversible`), which also tells the grid whether to show day
     headings (principle 4).
   - **Label says the current order**: "Newest first" / "Oldest first" for
     `dateTaken`; for other fields, "Highest first" / "Lowest first" (numbers) or
     "A to Z" / "Z to A" (text). A sort icon (down and up arrows) comes before the
     label. Below 600 px it is icon only (44 × 44 px).
   - **Accessible name**: "Sort order: Newest first. Reverse the order", with the
     same text as the tooltip.
   - **Pressing it** re-runs the query with `sort_order` reversed (the gallery's HTTP
     backend flips it in the session's query and drops its cached server page). Grid
     goes back to the first page of the new order. Preview stays on the same photo:
     its new position is total − 1 − old position.
   - The order lasts for the gallery session; nothing is written back to the chat.
3. **Edge-to-edge fluid grid.** CSS grid
   `repeat(N, minmax(0, 1fr))`, square tiles, 2 px gaps, 4 px radius. The column count
   follows the width (6 in a 720 px chat card, 11 in a 1280 px full screen; 3 at phone
   width in the design-only board B) instead of fixed 160 px tiles.
   **The tile size follows the width, in the chat card and in full screen alike**: a
   column is added as soon as a 112 px tile fits, which keeps tiles between 112 px and
   about 150 px, below 160 px. Thumbnails are 256 px, so they are never scaled up into
   visible JPEG/AVIF artifacts. **The rows fill the stage height, at least 3**: page
   size = columns × rows, spare pixels (less than a row) below the rows. In the chat
   card that is 3 rows, more once Preview has grown the stage for a portrait (board
   C); in full screen, as many rows as fit the screen (5 at 1280 × 800).
   (Superseded: tiles sized from the height in full screen, height ÷ 3, came out about
   220 px, showed fewer thumbnails and scaled them up visibly.)
4. **Grouped by day, only when sorted by date taken** (`sort_by: dateTaken`, the
   default). A small heading per day ("Saturday, June 14"), with no item count (a day
   can span server pages, so its count is not known from the loaded page). With any
   other sort order there are no headings. Each page is built on its own: a
   day that runs across two pages gets its heading again at the top of the next or
   previous page. Room for the headings is reserved, so every page has the same height
   and the chat does not jump (see [Decisions](#decisions)).
5. **Glass only over photos.** The caption chip, Details button, small-screen details
   overlay and video duration badge sit on dark glass (`rgba(20,20,19,.62)`, `.8` for
   the details overlay, with `backdrop-filter: blur(20px) saturate(1.6)` and a 0.5 px
   light border). Everything else, the docked details panel included, uses host tokens,
   so the theme follows the host.
6. **Nested corners from the host scale.** Stage 12 px, chips 10 px, tiles
   4 px, capsules `full`.
7. **One pager, same in every view.** A single pager, centered at the bottom: a 44 px
   round Previous button, the position, and a 44 px round Next button. No separate count
   on the left. In Grid it pages ("1–18 of 260"); in Preview it steps through items
   ("3 of 260"). It is the same control, at the same place, in both views and both
   containers. The duplicate top nav bar goes.
8. **Inside the safe area.** The host's `safeAreaInsets` are applied as padding on the
   root, in every container: the guidelines say safe areas are not mobile-only, and on
   desktop the composer can overlay the bottom of an inline app. Edge to edge means edge
   to edge **within** the safe area, and no control sits flush against an edge (the
   footer pager keeps its own padding above the bottom inset). Layout follows the
   container's size, not the display mode (a side panel reports `fullscreen` too).

### A · Grid view (chat card or full screen)

Board A shows it in the chat card; clicking a photo there opens C · Preview in the same
chat card.

- Host title bar above, Woof toolbar below it.
- At least 3 rows (principle 3), grouped by day; centered pager in the footer (principle 7).
- Clicking a tile opens that item in Preview, in the same container.
- Chat card: tile size from the width; height computed (toolbar + stage + footer), not
  a constant; 3 rows, more once Preview has grown the stage.
- Full screen: same tile size; as many rows as fit the screen (principle 3).

### B · Grid in the chat card on a phone (390 px) — design thinking only, not implemented

> Woof only works on desktop so far. This board checks that the design would scale down
> to a phone; nothing in it is part of this issue's implementation.

- Full width, 3 columns × 3 rows (9 a page), no vertical scroll inside the card.
- Same pager as A ("1–9 of 26"), with 48 px buttons in the thumb zone.
- Host title bar above the card, as in A.
- Tapping a photo opens Preview in the card; below 600 px the details are the
  full-width overlay, opened by the Details button on the photo (see C).

### C · Preview view (chat card or full screen)

Board C shows it in full screen; board A shows it in the chat card (click a photo in Play
mode); board B shows the small-screen variant with the details overlay.

- Toolbar as in principle 2 (title left; sort order button, then switcher, on the right).
- Stage: photo centered on a 12 px stage, with a glass caption chip at top left that
  shows **only the title** (the description; the date when there is none). On small
  screens, a 44 px round glass **Details** button at top right opens the details
  overlay; it uses a new "panel" icon (a rectangle with a vertical line on its right
  side) in place of today's `ⓘ` glyph.
- **Navigation strip** in the footer, inspired by macOS Finder's Gallery view: the
  pager of principle 7 (‹ "3 of 260" ›) sits in the center, surrounded by thumbnails of
  the adjacent items, the previous ones on its left and the next ones on its right. The
  current item has no thumbnail: the control takes its place.
  - The strip follows the selection: each time the current item changes (pager, arrow
    keys, click on a thumbnail), it recenters on it, so the neighbors always show.
  - **No scrollbar and no free scrolling** (decision, unlike Finder): the strip moves
    only with the selection.
  - It runs across pages like an infinite scroll: past the last item of a page it
    shows the first items of the next one, and fetches the next server page ahead of
    time. Only at the very first and last item of the result is one side empty.
  - As many thumbnails as fit on each side (about 5 of 44 px in a 720 px chat card, 7
    of 64 px in full screen); clicking one selects it.
  - No navigation arrows or capsule on the photo itself; the left/right arrow keys
    still step.
  - `role="group"` labelled "Photo navigation"; each thumbnail is a `<button>` with the
    same date-based label as a grid tile.
- Chat card: the stage (between toolbar and footer) starts at the Grid height and
  grows to fit the tallest item shown in Preview, up to twice that height; it never
  shrinks while the same search result is shown, so the footer pager stays under the
  pointer while stepping, and Grid fills the same height with more rows, so switching
  views does not make the chat jump. A new search result starts again from 3 rows. Full screen: the stage fills the space left by the toolbar and the strip.
- **Details, as in macOS Finder's Gallery view** (decision; replaces the earlier
  overlay-only design). The layout depends on the width available, not on the container:
  - **Large screens** (view at least 600 px wide, the breakpoint of the current
    implementation; e.g. the usual ~720 px chat card and full screen): a **docked panel**
    to the right of the stage, **always visible**, the same height as the stage, on host
    tokens (`--color-background-primary`, 0.5 px border, 12 px radius). Between stage and
    panel, a **resize handle** changes the panel's width (240–560 px, default 340 px,
    never more than half the view so the photo keeps at least half). The chosen width
    is **remembered for the current gallery session** (in `sessionStorage`, keyed by the
    session id, so it survives switching views or containers and a reload of the view;
    a new gallery session starts from the default). The host iframe may refuse storage:
    then the width is kept in memory only.
    Only the photo area reflows: its width shrinks or grows, **its height stays the
    same** as before the panel. The handle is a focusable window splitter
    (`role="separator"`, `aria-orientation="vertical"`, `aria-valuenow`), resizable
    with the left/right arrow keys as well as by dragging. No Details button and no
    close button in this mode. Sections are titled (Information, Camera, Location).
  - **Small screens** (below 600 px, e.g. a narrow chat column or side panel): the
    details stay an **overlay** covering the whole stage (full width and height), in dark glass
    (`rgba(20,20,19,.8)` + blur), opened by the Details button on the photo and closed
    by a 44 px close button at its top right or by Escape. Focus moves into it on open
    and back to the Details button on close. Sections are **not titled**, separated by
    a thin line.
  - **The title is not repeated** in the details: it is already on the photo.
  - **Section order** (both modes):
    1. Information: rating (`aria-label="Rated 4 out of 5"`), tags as hierarchical
       chips (ancestors muted, leaf emphasized), then date, file name, folder
       (partition) and dimensions; duration for a video.
    2. Camera: model + lens line, then 4 cells (ISO, aperture, shutter, focal) that
       wrap onto a second row when the width is short (each cell at least 64 px).
    3. Location: small map placeholder + coordinates.
  - Scrolls inside itself when taller than the stage, with an **always-visible vertical
    scrollbar** (thin thumb, no track).
  - Guidelines: the docked panel is the "collapsible sidebar" pattern the guidelines
    ask for in full screen. The small-screen overlay is anchored to the stage and
    dismissible, not a movable window, which keeps the risk behind "no floating panels"
    (clipping, z-index clashes) low.
- Video: same layout; codec, audio and the playability warning go in the Camera section of the details.

## Accessibility fixes included

| Today | Proposal |
|---|---|
| Tiles are `div role="button"` with no key handler (lint warning silenced) | Real `<button>`; Enter/Space work for free |
| Tile `alt` is the filename | `aria-label` "Photo, Sat, Jun 14, 2025, 9:12 AM" (date-based, filename as fallback), consistent with OEC-59 |
| `‹ › ⓘ ×` glyph buttons, no label | Stroke SVG icons, `aria-hidden`, plus `aria-label` on the button |
| No visible focus style | `:focus-visible` outline from `--color-ring-primary` (inset 3 px on tiles) |
| Pager buttons ~28 px high, info toggle 32 px | 44 px everywhere |
| Caption pills 0.72 rem (~11.5 px) | 12 px minimum |
| Disabled buttons at 0.35 opacity | `--color-text-tertiary` + `disabled`, still readable |
| White text over photos on a gradient scrim (contrast depends on the photo) | 62 % dark glass behind text: white stays ≥ 4.5:1 even over a white photo |
| Skeleton shimmer and crossfade always animate | Stopped under `prefers-reduced-motion: reduce` |
| Position change not announced | `aria-live="polite"` on "3 of 260" |
| Preview neighbors not reachable by keyboard | Adjacent thumbnails are `<button>`s in a labelled group around the pager |

## Related clean-up

- `global.css` fallbacks drift from the spec: `--border-radius-lg/xl` are 12/16 px
  (spec 10/12) and the border colors are 15/10/6 % (spec 40/30/15 %). Align them, and add
  the missing `--color-ring-*`, `--color-text-info`, `--color-background-info` and
  `--font-text-*` tokens the new design uses.

## Decisions

Former open questions, settled:

1. **Day headings only when sorted by date taken.** With any other sort order the
   grid has no headings. The heading is the day only: no item count (too complex when
   a day spans server pages) and no place caption (the partition folder name is not
   shown).
2. **Grouping across server pages.** Each page is built on its own. A day that spans
   two pages repeats its heading at the top of the next (or previous) page.
3. **Day headings in a page.** Room for the headings is reserved, so every page has
   the same height whatever the number of days on it, and the chat does not jump.
   The rows of tiles are kept (3 or more, principle 3); headings never take the place
   of tiles.
4. **Glass and `backdrop-filter` cost.** As proposed: glass only on the few controls
   over the stage, a flat 62 % fill on video badges. Measure in the Desktop WebView
   once implemented.
5. **Hosts without an expand trigger.** No Woof full-screen button on any host. A
   host that shows no trigger most likely supports neither full screen nor a side
   panel (as VS Code GitHub Copilot chat at first), so there is nothing to switch to.

## Implementation sub-issues

Split to keep each change small and testable on its own, in this order:

| Step | Issue | Scope | Depends on |
|---|---|---|---|
| a | [OEC-81a](81a_galleryNavigation.md) | Tokens, unified toolbar (no full-screen button, no status bar), fluid grid (tiles from the width, rows fill the height), single footer pager in Grid and Preview, inline height from the width and the tallest item shown | none |
| b | [OEC-81b](81b_galleryReverseSort.md) | Reverse sort button and API (`sort` field, reversed order as a new session) | a |
| c | [OEC-81c](81c_galleryDetailsPanel.md) | Preview stage with a definite height, caption chip, docked resizable details panel and narrow overlay | a |
| d | [OEC-81d](81d_galleryDayGrouping.md) | Day headings when sorted by date taken | a, b |
| e | [OEC-81e](81e_galleryThumbnailStrip.md) | Thumbnail strip around the pager, across server pages (media scope window, client page cache, prefetch) | a (best after c) |

### Implementation guard rails

Lessons from OEC-53 (discarded) and OEC-53b, binding on every sub-issue:

1. **The height chain is indefinite in the MCP iframe.** A box whose size matters gets
   it from its width (`aspect-ratio`) or from an explicit px height computed in JS;
   never from `height: 100%` alone.
2. **No `dvh` / `vh` in the chat card.** The host resizes the iframe to the height Woof
   reports, so a viewport-relative height feeds back into itself. Full screen may use
   `dvh`.
3. **Inline height depends on the width and on item dimensions only** (the stage grows
   for the tallest item shown in Preview, never shrinks), is reported with
   `notifyHostHeight`, rounded, and only when it changes. Never measured from content
   that depends on the iframe height.
4. **No vertical centering** of the grid (it broke the sizing in OEC-53b).
5. **Paging math stays in `lib/pagination.js`** and keeps `cols × 3` items per display
   page; a sub-issue that needs more (81e) adds to it, with tests, before touching the
   UI.
6. **Each sub-issue ships alone** and is checked by hand in Claude Desktop chat, Claude
   Desktop full screen and VS Code GitHub Copilot chat, light and dark, with a portrait,
   a landscape and a video, and with a result larger than one Wally server page.

## Future work (not in scope)

### D · Full-screen browse with filters

Board D sketches a richer full-screen Grid; it is not part of this issue and needs its
own spec.

- Collapsible left sidebar (host secondary background):
  - **Show**: segmented All / Photos / Videos
  - **Rating**: filter chips (Any, 3★ and up, 5★)
  - **Jump to**: list of days with counts (`aria-current` on the visible one)
- Main area on a raised primary surface (12 px radius), with the Grid view inside.
- To settle first: run the filters locally on the loaded page only (cheap, but counts
  are partial), or as a new `search_photos` query (exact, but a round trip)? The
  guidelines allow filtering in the app; anything needing interpretation goes to chat.
- In a narrow side panel the sidebar would collapse (below ~720 px).
