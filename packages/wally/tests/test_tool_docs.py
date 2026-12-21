"""Tests for the generated search tool documentation."""

from __future__ import annotations

import re

from ouestcharlie_toolkit.model import PHOTO_FIELDS, FieldType, is_sortable

from wally.tool_docs import (
    FIELD_FORMAT,
    FIELDS_DOC,
    FILTER_SYNTAX_DOC,
    SORT_SYNTAX_DOC,
    _full_text_filter_doc,
    full_text_columns,
    searchable_fields,
)


def test_every_used_field_type_has_a_format() -> None:
    """A field whose type has no format would make the module fail at import."""
    assert {f.type for f in PHOTO_FIELDS} <= set(FIELD_FORMAT)


def test_every_searchable_field_is_listed_with_its_hint() -> None:
    for fdef in searchable_fields():
        label = f"{fdef.name} ({fdef.hint})" if fdef.hint else fdef.name
        assert re.search(rf"(^|[\s,]){re.escape(label)}[,:]", FIELDS_DOC), label


def test_non_searchable_field_is_not_listed() -> None:
    assert not re.search(r"\borientation\b", FIELDS_DOC)


def test_sortable_line_matches_is_sortable() -> None:
    line = next(ln for ln in FIELDS_DOC.splitlines() if "Sortable:" in ln)
    listed = line.split("Sortable:", 1)[1].strip().rstrip(".").split(", ")
    assert listed == [f.name for f in PHOTO_FIELDS if is_sortable(f)]
    assert "orientation" not in listed


def test_full_text_columns_are_the_text_fields() -> None:
    assert full_text_columns() == [f.entry_attr for f in PHOTO_FIELDS if f.type is FieldType.TEXT]
    assert '"query": "canyon"' in FILTER_SYNTAX_DOC


def test_full_text_doc_leaves_out_columns_with_a_single_column() -> None:
    doc = _full_text_filter_doc(["description"])
    assert "searches description" in doc
    assert '"columns"' not in doc


def test_full_text_doc_mentions_columns_with_several_columns() -> None:
    doc = _full_text_filter_doc(["description", "title"])
    assert "searches description, title" in doc
    assert 'default to all of ["description", "title"]' in doc
    assert 'narrow with "columns"' in doc


def test_filter_doc_embeds_field_list_and_no_discovery_tool() -> None:
    assert "aspectRatio (displayed width ÷ height" in FILTER_SYNTAX_DOC
    assert "list_search_fields" not in FILTER_SYNTAX_DOC
    assert "list_search_fields" not in SORT_SYNTAX_DOC
