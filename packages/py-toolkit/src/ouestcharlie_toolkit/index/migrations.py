"""In-place upgrades of an existing Lance table: new columns, missing indexes."""

from __future__ import annotations

import logging

import lancedb
import pyarrow as pa
from lancedb.index import LabelList

from ouestcharlie_toolkit.index.schema import PHOTO_SCHEMA

_log = logging.getLogger(__name__)


# Columns derived from other columns of the same row: a migration fills them from the
# existing rows instead of adding them as all-null, so filters on them match rows
# indexed before the column existed, without a reindex. Each entry is a list of
# (sql_expression, where) steps: the first adds the column, the next ones update the
# rows matching ``where``. Lance's add_columns rejects CASE, hence the separate steps.
_DERIVED_COLUMNS: dict[str, list[tuple[str, str | None]]] = {
    # Mirrors model.fields.displayed_aspect_ratio: axes swapped for EXIF orientation 5–8;
    # NULLIF turns a zero dimension into NULL like a missing one.
    "aspect_ratio": [
        ("CAST(NULLIF(width, 0) AS DOUBLE) / NULLIF(height, 0)", None),
        ("CAST(NULLIF(height, 0) AS DOUBLE) / NULLIF(width, 0)", "orientation IN (5, 6, 7, 8)"),
    ],
}


async def _add_derived_column(
    table: lancedb.table.AsyncTable, name: str, steps: list[tuple[str, str | None]]
) -> None:
    (first_expr, _), *updates = steps
    await table.add_columns({name: first_expr})
    for expr, where in updates:
        await table.update(where=where, updates_sql={name: expr})


async def migrate_table(table: lancedb.table.AsyncTable) -> None:
    """Add any columns present in PHOTO_SCHEMA that are missing from the on-disk table.

    Derived columns (``_DERIVED_COLUMNS``) are computed from the existing rows; the
    others are added as all-null.
    """
    try:
        disk_schema = await table.schema()
        existing = set(disk_schema.names)
    except Exception as exc:
        _log.debug("Lance migration: could not read schema: %s", exc)
        return
    for field in PHOTO_SCHEMA:
        if field.name not in existing:
            try:
                if field.name in _DERIVED_COLUMNS:
                    await _add_derived_column(table, field.name, _DERIVED_COLUMNS[field.name])
                else:
                    await table.add_columns(pa.schema([field]))
                _log.info("Lance migration: added column %r", field.name)
            except Exception as exc:
                _log.warning("Lance migration: could not add column %r: %s", field.name, exc)


async def ensure_tag_terms_index(table: lancedb.table.AsyncTable) -> None:
    """Create the LABEL_LIST index backing array_has(tag_terms, …) filters if absent.

    Rows written after the index was built are still matched (scanned) until
    ``maintain()`` optimizes the table, so this only affects speed.
    """
    try:
        if any(idx.columns == ["tag_terms"] for idx in await table.list_indices()):
            return
        await table.create_index("tag_terms", config=LabelList(), replace=True)
    except Exception as exc:
        _log.debug("tag_terms index creation skipped: %s", exc)
