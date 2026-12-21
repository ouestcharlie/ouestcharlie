"""Tests for FTS filter validation and WHERE clause behaviour for TEXT fields."""

from __future__ import annotations

import contextlib

import pytest
from ouestcharlie_toolkit.index import PHOTO_TABLE_NAME, FtsFilter, LanceIndex, SummaryStore
from ouestcharlie_toolkit.model import PHOTO_FIELDS, SCHEMA_VERSION, PhotoEntry, RootSummary
from ouestcharlie_toolkit.storage import LocalBackend

from wally.agent import _build_fts_filter
from wally.searcher import (
    FilterGroup,
    FilterLeaf,
    SearchPredicate,
    StringFilter,
    _build_where_clause,
    get_summary,
    search_photos,
)
from wally.tool_docs import full_text_columns

# ---------------------------------------------------------------------------
# _build_fts_filter — validation
# ---------------------------------------------------------------------------


def test_none_returns_none():
    assert _build_fts_filter(None) is None


def test_valid_single_column_returns_fts_filter():
    result = _build_fts_filter({"query": "Canyon", "columns": ["description"]})
    assert isinstance(result, FtsFilter)
    assert result.query == "Canyon"
    assert result.columns == ["description"]


def test_valid_multiple_columns_accepted():
    result = _build_fts_filter({"query": "sunset", "columns": ["description"]})
    assert result.columns == ["description"]


def test_missing_query_raises():
    with pytest.raises(ValueError, match="query must be a non-empty string") as exc_info:
        _build_fts_filter({"columns": ["description"]})
    assert 'Expected {"query"' in str(exc_info.value)


def test_empty_query_raises():
    with pytest.raises(ValueError, match="query must be a non-empty string") as exc_info:
        _build_fts_filter({"query": "", "columns": ["description"]})
    assert 'Expected {"query"' in str(exc_info.value)


def test_non_string_query_raises():
    with pytest.raises(ValueError, match="query must be a non-empty string") as exc_info:
        _build_fts_filter({"query": 42, "columns": ["description"]})
    assert 'Expected {"query"' in str(exc_info.value)


def test_missing_columns_defaults_to_all():
    result = _build_fts_filter({"query": "Canyon"})
    assert result.columns == full_text_columns()


def test_empty_columns_defaults_to_all():
    result = _build_fts_filter({"query": "Canyon", "columns": []})
    assert result.columns == full_text_columns()


def test_non_list_columns_raises():
    with pytest.raises(ValueError, match="columns must be a list") as exc_info:
        _build_fts_filter({"query": "Canyon", "columns": "description"})
    message = str(exc_info.value)
    for column in full_text_columns():
        assert column in message


def test_non_text_column_raises():
    with pytest.raises(ValueError, match="non-TEXT field"):
        _build_fts_filter({"query": "Canyon", "columns": ["make"]})


def test_unknown_column_raises():
    with pytest.raises(ValueError, match="non-TEXT field"):
        _build_fts_filter({"query": "Canyon", "columns": ["nonexistent"]})


def test_error_lists_full_text_columns():
    with pytest.raises(ValueError, match="Full-text columns: description"):
        _build_fts_filter({"query": "Canyon", "columns": ["rating"]})


# ---------------------------------------------------------------------------
# _build_where_clause — TEXT fields produce no SQL
# ---------------------------------------------------------------------------


def test_text_field_in_predicate_produces_no_clause():
    """FieldType.TEXT fields in predicate filters are silently skipped."""
    result = _build_where_clause(
        SearchPredicate(
            root=FilterGroup(children=[FilterLeaf("description", StringFilter(value="Canyon"))])
        ),
        PHOTO_FIELDS,
    )
    assert result is None


def test_text_field_does_not_bleed_into_combined_clause():
    """TEXT filter doesn't pollute a combined predicate that has real SQL filters."""
    result = _build_where_clause(
        SearchPredicate(
            root=FilterGroup(
                children=[
                    FilterLeaf("description", StringFilter(value="Canyon")),
                    FilterLeaf("make", StringFilter(value="nikon")),
                ]
            )
        ),
        PHOTO_FIELDS,
    )
    assert result is not None
    assert "description" not in result
    assert "lower(make) LIKE '%nikon%'" in result


# ---------------------------------------------------------------------------
# End-to-end: query-only full_text_filter on a real index
# ---------------------------------------------------------------------------


@pytest.fixture()
def backend(tmp_path) -> LocalBackend:
    return LocalBackend(root=tmp_path)


def _entry(filename: str, content_hash: str, description: str) -> PhotoEntry:
    return PhotoEntry(
        filename=filename, content_hash=content_hash, searchable={"description": description}
    )


async def _index(backend: LocalBackend, photos: list[PhotoEntry]) -> None:
    """Write photos to LanceDB and ensure the thin summary.json marker exists."""
    lance_index = await LanceIndex.open(backend, PHOTO_TABLE_NAME, create_if_missing=True)
    await lance_index.upsert_partition("", photos, None)

    store = SummaryStore(backend)
    with contextlib.suppress(FileExistsError):
        await store.create_summary(RootSummary(schema_version=SCHEMA_VERSION))


@pytest.mark.asyncio
async def test_search_photos_query_only_matches_same_as_explicit_columns(
    backend: LocalBackend,
) -> None:
    """A query-only full_text_filter searches every full-text column, matching the
    same photos as an explicit ``columns: ["description"]``."""
    await _index(
        backend,
        [
            _entry("a.jpg", "aa", "Climbing the red canyon wall"),
            _entry("b.jpg", "bb", "Sandy beach waves"),
        ],
    )
    fts_default = _build_fts_filter({"query": "climbing"})
    fts_explicit = _build_fts_filter({"query": "climbing", "columns": ["description"]})

    result_default = await search_photos(backend, SearchPredicate(), fts_filter=fts_default)
    result_explicit = await search_photos(backend, SearchPredicate(), fts_filter=fts_explicit)

    assert result_default.total_count == result_explicit.total_count == 1
    assert [m.filename for m in result_default.matches] == [
        m.filename for m in result_explicit.matches
    ]
    assert [m.filename for m in result_default.matches] == ["a.jpg"]


@pytest.mark.asyncio
async def test_get_summary_query_only_matches_same_as_explicit_columns(
    backend: LocalBackend,
) -> None:
    """get_summary with a query-only full_text_filter scopes the same photos as an
    explicit ``columns: ["description"]``."""
    await _index(
        backend,
        [
            _entry("a.jpg", "aa", "Climbing the red canyon wall"),
            _entry("b.jpg", "bb", "Sandy beach waves"),
        ],
    )
    fts_default = _build_fts_filter({"query": "climbing"})
    fts_explicit = _build_fts_filter({"query": "climbing", "columns": ["description"]})

    summary_default = await get_summary(backend, SearchPredicate(), fts_filter=fts_default)
    summary_explicit = await get_summary(backend, SearchPredicate(), fts_filter=fts_explicit)

    assert summary_default.media_count == summary_explicit.media_count == 1


def test_wrong_key_produces_error_with_shape_and_columns():
    """A full_text_filter with the wrong key ("text" instead of "query") fails with
    an error naming the expected shape and the valid columns."""
    with pytest.raises(ValueError, match="query must be a non-empty string") as exc_info:
        _build_fts_filter({"text": "climbing"})
    message = str(exc_info.value)
    assert 'Expected {"query"' in message
    for column in full_text_columns():
        assert column in message
