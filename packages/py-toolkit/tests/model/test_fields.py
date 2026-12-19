"""Tests for the searchable-field taxonomy, including sortability."""

from __future__ import annotations

import pytest

from ouestcharlie_toolkit.model.fields import (
    PHOTO_FIELDS,
    SORTABLE_FIELD_TYPES,
    FieldType,
    displayed_aspect_ratio,
    is_sortable,
)


def _field(name: str):
    return next(f for f in PHOTO_FIELDS if f.name == name)


def test_scalar_fields_are_sortable() -> None:
    for name in ("dateTaken", "rating", "aperture", "make", "hasAudio"):
        assert is_sortable(_field(name)), name


def test_collection_gps_and_text_fields_are_not_sortable() -> None:
    for name in ("tags", "gps", "description"):
        assert not is_sortable(_field(name)), name


def test_sortable_types_exclude_non_scalar_types() -> None:
    for non_scalar in (
        FieldType.STRING_COLLECTION,
        FieldType.GPS_BOX,
        FieldType.TEXT,
        FieldType.DESCRIPTIVE,
    ):
        assert non_scalar not in SORTABLE_FIELD_TYPES


# ---------------------------------------------------------------------------
# searchable flag and aspectRatio
# ---------------------------------------------------------------------------


def test_orientation_is_stored_but_not_searchable() -> None:
    fdef = _field("orientation")
    assert fdef.searchable is False
    assert fdef.sidecar_attr == "orientation"  # still read into PhotoEntry
    assert not is_sortable(fdef)


def test_aspect_ratio_is_a_derived_float_field() -> None:
    fdef = _field("aspectRatio")
    assert fdef.type is FieldType.FLOAT_RANGE
    assert fdef.entry_attr == "aspect_ratio"
    assert fdef.sidecar_attr is None
    assert fdef.hint
    assert is_sortable(fdef)


@pytest.mark.parametrize(
    ("width", "height", "orientation", "expected"),
    [
        (4000, 3000, 1, 4000 / 3000),
        (4000, 3000, None, 4000 / 3000),  # videos: stored as displayed
        (4000, 3000, 6, 3000 / 4000),  # phone portrait stored landscape
        (4000, 3000, 5, 3000 / 4000),
        (4000, 3000, 7, 3000 / 4000),
        (4000, 3000, 8, 3000 / 4000),
        (4000, 3000, 3, 4000 / 3000),  # 180°: no swap
        (3000, 4000, 1, 3000 / 4000),  # HEIC/AVIF decoded upright, orientation 1
        (None, 3000, 1, None),
        (4000, None, 6, None),
        (0, 3000, 1, None),
        (4000, 0, 8, None),
    ],
)
def test_displayed_aspect_ratio(width, height, orientation, expected) -> None:
    assert displayed_aspect_ratio(width, height, orientation) == expected
