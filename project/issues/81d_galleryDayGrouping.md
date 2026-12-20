# OEC-81d: Gallery grid — day headings when sorted by date taken

#status:draft

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

Parent: [OEC-81](81_galleryLookAndFeel.md), principle 4 and decisions 1–3.
Depends on: [81a](81a_galleryNavigation.md) (fluid grid, inline height) and
[81b](81b_galleryReverseSort.md) (`sort` field in the session data). If 81d lands
before 81b, it adds `sort.by` / `sort.order` itself and 81b only adds `reversible`.

## Context

OEC-81 decided:

- headings only when the result is sorted by date taken;
- the day only ("Saturday, June 14"), no item count, no place;
- each page is built on its own, so a day that continues on the next page repeats its
  heading there;
- room for the headings is reserved, so every page has the same height, and the 3 rows
  of tiles are kept.

The mock-up (board A) breaks the row at each new day: a day starts on a new row. That
makes the number of items per page depend on the days on it, so the display page size
would no longer be `cols × 3`. The paging math (`lib/pagination.js`: display pages
inside server pages, ranges like "1–18 of 260") relies on that fixed size, and paging is
where the gallery had most of its trouble.

This step therefore proposes a layout that **keeps `cols × 3` items per page** and adds
headings without touching the paging: a reserved heading band above each row.

---

## Changes

### 1. Heading bands

**Files:** `ouestcharlie-woof/gallery/src/components/MediaGrid.svelte`, new
`lib/grouping.js`

- When `sort.by === 'dateTaken'`, each of the 3 rows has a **band above it**, 24 px
  high, always rendered (empty or not), so the page height is constant.
- Tiles keep flowing as today: no row break, `cols × 3` items per page.
- What a band shows:
  - first row of the page: the day of its first tile (this repeats a continuing day at
    the top of each page);
  - any row: a label at the column where a new day starts (the tile whose day differs
    from the tile before it), with a thin vertical divider at that column's left edge;
  - a row that continues the previous row's day, with no new day in it: empty band.
- Each label is clipped to the room until the next label (ellipsis). Long format
  ("Saturday, June 14") when at least 3 tiles wide, short ("Sat, Jun 14") otherwise; one
  tile (112 px minimum, 81a) fits the short format. Add the year when the page spans
  more than one year.
- Day = the calendar date of `dateTaken` as stored (local capture time, see OEC-39e), no
  time-zone conversion. Missing `dateTaken`: "Unknown date".
- `lib/grouping.js`: pure function `dayBands(pageMatches, cols)` → for each row, a list
  of `{ col, label }`. All the logic above lives there.
- Labels are `role="heading"` `aria-level="2"`, placed before their row in DOM order.

### 2. Height

**File:** `ouestcharlie-woof/gallery/src/App.svelte`

Add `3 × 24 px` to the inline height (81a formula) and to the full-screen tile size
calculation when headings are on. Headings are on or off for the whole result (they
depend on `sort.by` only; reversing keeps `dateTaken`), so the card height does not
change while paging.

### 3. Mock-up

Update board A of the design canvas to the band layout once this spec is accepted.

### 4. Tests

- `grouping.test.js`: one day on the page; a day change at a row start and mid-row;
  several changes in one row (short labels); a day continuing from the previous page
  (label on the first row); missing dates; more than one year.
- `MediaGrid.test.js`: no bands when `sort.by` is not `dateTaken`; 3 bands always
  present otherwise; items per page still `cols × 3`.

### 5. Documentation

`ouestcharlie-woof/doc/design/woof_LLD.md`: grid grouping.

---

## Open question

1. **Band layout or row breaks?** The bands keep the paging untouched and the height
   fixed; a new day mid-row is marked by a divider and a label rather than a new row.
   Row breaks (as in the mock-up) read more like a photo app, but make the page size
   vary with the days on it: the range label, the server-page crossing and the "same
   height" rule would all need new logic. Recommendation: bands now, row breaks only if
   the bands do not read well in practice.

---

## Verification

- Sort by date taken, chat card and full screen: bands above the 3 rows; a day starting
  mid-row shows its label and divider at the right column; a long trip spread over
  several pages repeats its day at the top of each page.
- Many days on one page (one photo a day): labels fall back to the short format and
  never overlap.
- Sort by another field: no bands, same layout as after 81a.
- The card does not change height while paging.
