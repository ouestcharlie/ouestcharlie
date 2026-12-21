"""Search tool documentation shared by every MCP layer exposing photo search.

The texts are embedded in the ``search_photos`` and ``get_summary`` tool
descriptions. The field list is generated from ``PHOTO_FIELDS`` so the
descriptions always match the searchable fields; no separate tool is needed to
discover them.

This module imports only the toolkit's field model, so that a process
embedding these texts does not load the search stack.
"""

from __future__ import annotations

import json
import textwrap

from ouestcharlie_toolkit.model.fields import PHOTO_FIELDS, FieldDef, FieldType, is_sortable

# Value format per field type, as shown in the tool descriptions and repeated in
# validation errors. DESCRIPTIVE has no field and no format.
FIELD_FORMAT: dict[FieldType, str] = {
    FieldType.DATE_RANGE: (
        '{"min", "max"} ISO date, partial ok ("2024", "2024-07", "2024-07-14T18:30")'
    ),
    FieldType.INT_RANGE: '{"min", "max"} integers, either optional',
    FieldType.FLOAT_RANGE: '{"min", "max"} numbers, either optional',
    FieldType.STRING_MATCH: (
        '"text" (substring, case-insensitive) or '
        '{"value": "...", "mode": "startswith"|"contains"|"exact"}'
    ),
    FieldType.STRING_COLLECTION: '["a", "b"], all must match',
    FieldType.BOOL: "true or false; items with no value are excluded",
    FieldType.GPS_BOX: '{"minLat", "maxLat", "minLon", "maxLon"} decimal degrees, all optional',
    FieldType.TEXT: 'full-text only: full_text_filter {"query": "..."}',
}

# Order in which field types are listed.
_TYPE_ORDER = (
    FieldType.DATE_RANGE,
    FieldType.STRING_COLLECTION,
    FieldType.STRING_MATCH,
    FieldType.INT_RANGE,
    FieldType.FLOAT_RANGE,
    FieldType.BOOL,
    FieldType.GPS_BOX,
)


def searchable_fields() -> list[FieldDef]:
    """Fields accepted as filter keys: everything in PHOTO_FIELDS but non-searchable
    and full-text-only fields."""
    return [f for f in PHOTO_FIELDS if f.searchable and f.type is not FieldType.TEXT]


def sortable_field_names() -> list[str]:
    return [f.name for f in PHOTO_FIELDS if is_sortable(f)]


def full_text_columns() -> list[str]:
    return [f.entry_attr for f in PHOTO_FIELDS if f.searchable and f.type is FieldType.TEXT]


def _field_label(fdef: FieldDef) -> str:
    return f"{fdef.name} ({fdef.hint})" if fdef.hint else fdef.name


def _fields_doc() -> str:
    lines = ["Fields, by value format:"]
    fields = searchable_fields()
    for ftype in _TYPE_ORDER:
        names = [_field_label(f) for f in fields if f.type is ftype]
        if names:
            lines.append(f"- {', '.join(names)}: {FIELD_FORMAT[ftype]}")
    lines.append(f"Sortable: {', '.join(sortable_field_names())}.")
    return "\n".join(lines)


FIELDS_DOC = _fields_doc()

# One text per tool parameter, without the "name:" prefix, so each layer can place
# it in its own ``Args:`` section (and docstring parsers attach it to the parameter).
FILTERS_DOC = f"""\
One field {{"name": value}}, or {{"all": [...]}} (AND) / {{"any": [...]}} (OR) groups,
nestable:
    {{"all": [{{"dateTaken": {{"min": "2024-07", "max": "2024-08"}}}},
             {{"any": [{{"make": "nikon"}}, {{"make": "canon"}}]}},
             {{"tags": ["Alps"]}}]}}
Tags are "|"-separated paths ("Places|Europe|France"): a path matches its whole
subtree, a bare name matches at any level, case is ignored, and all listed tags
must match.
{FIELDS_DOC}"""


def _full_text_filter_doc(columns: list[str]) -> str:
    """``columns`` is mentioned only when there is more than one full-text column
    to choose from: with one, the key carries no information."""
    columns_clause = (
        f' Searched columns default to all of {json.dumps(columns)}; narrow with "columns".'
        if len(columns) > 1
        else ""
    )
    return f"""\
{{"query": "canyon"}}: searches {", ".join(columns)}, relevance-ranked; can be
combined with filters.{columns_clause}"""


FULL_TEXT_FILTER_DOC = _full_text_filter_doc(full_text_columns())

SORT_BY_DOC = 'A sortable field (default "dateTaken").'
SORT_ORDER_DOC = '"asc" or "desc" (default "desc").'


def _args(**docs: str) -> str:
    """Render ``name: text`` entries for an ``Args:`` section, continuation lines
    indented under their entry."""
    return "\n".join(
        f"{name}: " + textwrap.indent(text, "    ").lstrip() for name, text in docs.items()
    )


# Complete Args entries for layers that embed the whole syntax as is.
FILTER_SYNTAX_DOC = _args(filters=FILTERS_DOC, full_text_filter=FULL_TEXT_FILTER_DOC)
SORT_SYNTAX_DOC = _args(sort_by=SORT_BY_DOC, sort_order=SORT_ORDER_DOC)
