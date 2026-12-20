# OEC-81e: Gallery preview — thumbnail strip around the pager

#status:draft

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

Parent: [OEC-81](81_galleryLookAndFeel.md), section C ("Navigation strip").
Depends on: [81a](81a_galleryNavigation.md) (footer pager, Preview crossing server
pages, percentage sprite placement). Independent of 81b–81d, but best after 81c, whose
stage defines the space left for the footer.

## Context

In Preview, the footer pager ("3 of 260") gets thumbnails of the adjacent items on both
sides, as in macOS Finder's Gallery view. The strip follows the selection, has no
scrollbar and no free scrolling, and runs across pages: past the end of a server page it
shows the first items of the next one.

Showing neighbors across a server page boundary means the client holds **more than one
server page** at a time and prefetches the next one. Two things in the current code
stand in the way:

- **The client keeps one server page.** `App.svelte` holds `matches` of the current
  server page only (`fetchServerPage` replaces them).
- **The server serves media of the current server page only.** `_media_in_session`
  ([`http_server.py`](../../../ouestcharlie-woof/src/woof/http_server.py)) checks the
  session's `matches`, which `fetch_page` replaces. Prefetching page N+1 would make
  every thumbnail and preview of page N fail with 403.

Both must change before the strip itself, and both touch the paging, so they come first
and are tested on their own.

---

## Changes

### 1. Server: media scope over recent pages

**Files:** `ouestcharlie-woof/src/woof/gallery_session_manager.py`, `http_server.py`

- `SessionHandler` keeps the matches of the **last 3 fetched server pages** (current
  and its neighbors), in a small bounded dict keyed by page. `matches` stays the current
  page, as today.
- `_session_matches` returns the union of those pages (and, for chained sessions, of
  their sub-sessions' recent pages).
- Memory stays bounded (3 pages of at most 500 matches per session).

### 2. Client: server page cache

**Files:** `ouestcharlie-woof/gallery/src/App.svelte`, new `lib/pageCache.js`

- `pageCache`: at most 3 server pages (`Map` page → matches), evicting the farthest from
  the current page. Pure module with its own tests.
- Absolute-index helpers: `itemAt(absIndex)` (or `null` while its page is loading) and
  `pageOf(absIndex)`, built on `itemOffset` from 81a.
- `MediaGrid` keeps receiving the current server page's `matches`: the grid is not
  changed by this step.
- Prefetch: when the selection is within *k* items of either end of its server page
  (*k* = thumbnails per side), fetch the neighbor page into the cache. A prefetch never
  changes the current page or the selection.

### 3. Strip

**Files:** `PreviewPanel.svelte` (or a new `components/NavStrip.svelte`), `App.svelte`

- Footer layout in Preview: `[previous thumbnails | pager | next thumbnails]`; the
  thumbnail groups are `flex: 1; min-width: 0; overflow: hidden`, aligned toward the
  pager. The current item has no thumbnail.
- Thumbnail size: 44 px in the chat card, 64 px in full screen; 4 px gap, 6 px radius.
  Per side: `floor((sideWidth + 4) / (size + 4))`, from the measured footer width.
- Computed from the selection on each render: no scroll position, no scrollbar, nothing
  to keep in sync. Changing the selection (pager, arrow keys, a thumbnail) recenters it
  by construction.
- Each thumbnail is a `<button>` with the same date-based `aria-label` as a grid tile,
  inside `role="group"` labelled "Photo navigation". Clicking one selects it, which
  can move to another server page (already cached).
- An item whose page is still loading shows a skeleton thumbnail. At the very first
  and last item of the result, one side is empty.
- Sprite placement: the percentage technique from 81a.
- Footer height: 64 px in the chat card (the same in Grid and Preview, so switching
  views does not change the card height); 80 px in full screen.

### 4. Tests

- `test_gallery_session_manager.py` / `test_http_server.py`: after fetching page N+1,
  media of page N are still served; media of page N−2 (evicted) are refused.
- `pageCache.test.js`: eviction order, `itemAt` across a page boundary, `null` while
  loading.
- `App.test.js`: prefetch triggers near the end and the start of a server page and
  never changes the selection.
- Strip tests: count per side from the width; no thumbnail for the current item;
  clicking a thumbnail selects it; empty side at the ends of the result.

### 5. Documentation

`ouestcharlie-woof/doc/design/woof_LLD.md`: media scope window, client page cache,
prefetch rule.

---

## Verification

With a result larger than two Wally server pages (more than 1,000 items):

- Step through a server page boundary with the pager, the arrow keys and the
  thumbnails: neighbors show on both sides all the way; no thumbnail or preview fails
  to load (no 403 in the server log).
- Back in Grid after crossing: the grid shows the right page and its thumbnails load.
- Chat card: the card height is the same in Grid and Preview.
- First and last item of the result: one side of the strip is empty, the pager button
  on that side is disabled.
