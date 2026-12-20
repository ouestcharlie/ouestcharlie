# OEC-81b: Gallery reverse sort order — toolbar button and API

#status:draft

Status flow: draft (write spec) -> open (review spec) -> todo (spec validated) -> ongoing (implementation started) -> done (merged)

Parent: [OEC-81](81_galleryLookAndFeel.md), principle 2 ("Sort order button").
Depends on: [81a](81a_galleryNavigation.md) (toolbar).

## Context

A search result opens in its `search_photos` order (default `dateTaken`, `desc`).
Reversing it today means asking Claude for a new search. This step adds a button in the
toolbar, left of the view switcher, that reverses the order in place, when the order can
be reversed.

Two facts of the current backend shape the design:

- **A session can back two gallery cards.** `browse_gallery` with a single session id
  returns that id unchanged
  ([`GallerySessionManager.merge`](../../../ouestcharlie-woof/src/woof/gallery_session_manager.py)),
  so re-opening the same search shows the same session object twice.
- **Media access is scoped to the session's loaded matches.** `_media_in_session`
  ([`http_server.py`](../../../ouestcharlie-woof/src/woof/http_server.py)) only serves
  thumbnails and previews of matches in the session's current server page.

Reversing the order **in place** would flip the other card, and would replace the
matches its thumbnails rely on. So the reversed order is a **new session**, derived from
the first one.

---

## Changes

### 1. Session sort information

**File:** `ouestcharlie-woof/src/woof/gallery_session_manager.py`

- `SessionHandler.sort` property: `{"by": str | None, "order": "asc" | "desc" | None,
  "reversible": bool}`, read from `queryArgs`.
- `reversible` is true only for a plain `SessionHandler` that has a library, an agent and
  a `sort_by` in its query. False for a `ChainedSessionHandler` and for a flattened
  merge (no library), whose results have no single order; `by` and `order` are `None`
  there.
- `transfert_object()` adds `"sort"`. 81d uses `sort.by` to decide on day headings.

### 2. Reverse route

**File:** `ouestcharlie-woof/src/woof/http_server.py` (route table line ~335, URL scheme
in the module docstring)

`POST /gallery/{session_id}/results/reverse`

- Unknown session: 404. Not reversible: 409 `{"error": "not_reversible"}`.
- Otherwise: build a new `SessionHandler` with the same library and agent and the query
  with `sort_order` flipped; fetch page 0 from Wally (its `totalCount` and `pageSize`
  win: the library may have changed); store it under a new `secrets.token_urlsafe(16)`
  id, as `merge` does; return `{"session_id": <new>, ...transfert_object()}`.
- The original session is not touched.
- Add `GallerySessionManager.reverse(session_id)` so the route stays thin; it uses
  `_add_session` (same eviction).

### 3. Client API

**File:** `ouestcharlie-woof/gallery/src/lib/api.svelte.js`

`reverseSession(sessionId)`: `POST` to the route; returns the new id and session data.
The media URLs must then use the new id (`initSessionId`).

### 4. Toolbar button

**Files:** `ouestcharlie-woof/gallery/src/App.svelte`, `lib/format.js`

- Shown only when `sort.reversible`. Left of the switcher, same capsule style, 40 px
  high; below 600 px wide, icon only (44 × 44 px).
- Label from the current order: `dateTaken` → "Newest first" / "Oldest first";
  numeric fields → "Highest first" / "Lowest first"; text fields → "A to Z" / "Z to A";
  unknown → "Descending" / "Ascending". The field-to-kind map lives in `format.js`.
- Accessible name and tooltip: "Sort order: Newest first. Reverse the order".
- Pressing it:
  1. disables the button (`aria-busy`) and shows the grid skeleton;
  2. if the other order's session id is already known and still alive, uses it (no new
     session); otherwise calls `reverseSession`. The client keeps both ids, so pressing
     twice returns to the original session instead of creating a third one. A 404 on
     the known id falls back to `reverseSession`;
  3. applies the session **without** resetting the view (`applySession` sets
     `view = 'grid'` today: add a parameter);
  4. Grid: first page of the new order. Preview: the same item, at position
     `total − 1 − oldPosition`; fetch its server page if it is not page 0. With ties in
     the sort key the item there may differ; keep that position anyway.
- On error: the order stays as it was and the footer shows the error (81a).
- The order lasts for the gallery card; nothing is sent back to the chat.

### 5. Localization

The labels above, plus the accessible name pattern, in `gallery/messages/*.json`.

### 6. Tests

- `test_gallery_session_manager.py`: `sort` for a plain, a chained and a flattened
  session; `reverse` builds a new session with the flipped order and leaves the
  original unchanged.
- `test_http_server.py`: reverse returns a new id; the agent receives the flipped
  `sort_order` and `page: 0`; 409 for a merged session; 404 for an unknown id; media of
  the new session's page are served under the new id; the original id still serves its
  own media.
- `App.test.js`: button hidden when not reversible; labels per field kind; second press
  reuses the original id; Preview keeps the mirrored position; view not reset.

### 7. Documentation

`ouestcharlie-woof/doc/design/woof_LLD.md`: new route, `sort` field, why reversing
creates a session.

---

## Verification

- Single search, Grid: press → oldest first from page 1; press again → newest first,
  no new session created (check the server log).
- Single search, Preview on item 3 of 260: press → the same photo, now 258 of 260.
- A result larger than one Wally server page: reverse, then page to the end; thumbnails
  load on every page.
- Two searches merged: no button.
- The same search open in two cards: reversing one leaves the other unchanged, with its
  thumbnails still loading.
- Sort by another field (e.g. rating): labels "Highest first" / "Lowest first".
