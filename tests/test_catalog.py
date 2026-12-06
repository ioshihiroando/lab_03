import json
from dataclasses import FrozenInstanceError, replace
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from catalog.catalog import Catalog
from catalog.errors import (
    CorruptedFileError,
    DuplicateIdError,
    InvalidItemError,
    ItemNotFoundError,
    UnsupportedFileVersionError,
)
from catalog.models import Classroom, ClassroomCategory
from catalog.storage import FORMAT_VERSION, load_catalog, save_catalog


def make_classrooms():
    date = datetime(2026, 9, 1, 9, 30)
    return (
        Classroom("lecture-hall", "Лекционная аудитория", ClassroomCategory.LECTURE, date, 60, 1),
        Classroom("computer-lab", "Компьютерный класс", ClassroomCategory.COMPUTER, date, 24, 2),
        Classroom("seminar-room", "Семинарская аудитория", ClassroomCategory.SEMINAR, date, 18, 2),
    )


def test_valid_classroom():
    room, _, _ = make_classrooms()
    assert room.id == "lecture-hall"
    assert room.name == "Лекционная аудитория"
    assert room.category is ClassroomCategory.LECTURE


def test_blank_id_is_rejected():
    room, _, _ = make_classrooms()
    with pytest.raises(InvalidItemError):
        replace(room, id=" ")


def test_empty_name_is_rejected():
    room, _, _ = make_classrooms()
    with pytest.raises(InvalidItemError):
        replace(room, name="")


def test_unknown_category_is_rejected():
    room, _, _ = make_classrooms()
    with pytest.raises(InvalidItemError):
        replace(room, category="неизвестная категория")


def test_string_date_is_rejected():
    room, _, _ = make_classrooms()
    with pytest.raises(InvalidItemError):
        replace(room, date="2026-09-01")


def test_zero_capacity_is_rejected():
    room, _, _ = make_classrooms()
    with pytest.raises(InvalidItemError):
        replace(room, capacity=0)


def test_boolean_floor_is_rejected():
    room, _, _ = make_classrooms()
    with pytest.raises(InvalidItemError):
        replace(room, floor=True)


def test_add_get_and_remove():
    room, _, _ = make_classrooms()
    catalog = Catalog()

    assert catalog.add(room) is None
    assert catalog.get(room.id) == room
    assert room.id in catalog
    assert len(catalog) == 1

    catalog.remove(room.id)

    assert room.id not in catalog
    assert len(catalog) == 0
    with pytest.raises(ItemNotFoundError):
        catalog.remove(room.id)


def test_duplicate_id_is_rejected():
    room, _, _ = make_classrooms()
    catalog = Catalog()
    catalog.add(room)

    with pytest.raises(DuplicateIdError):
        catalog.add(replace(room, name="Большая лекционная аудитория"))

    assert list(catalog) == [room]


def test_stored_classroom_cannot_be_modified():
    room, _, _ = make_classrooms()
    catalog = Catalog()
    catalog.add(room)

    with pytest.raises(FrozenInstanceError):
        catalog.get(room.id).capacity = 0

    assert catalog.get(room.id).capacity == 60


def test_find_by_category_and_name():
    lecture, lab, seminar = make_classrooms()
    another_lab = replace(lab, id="computer-lab-east", name="Второй компьютерный класс")
    catalog = Catalog()
    for room in (lecture, lab, seminar, another_lab):
        catalog.add(room)

    result = catalog.find_by_category(ClassroomCategory.COMPUTER)
    assert result == [lab, another_lab]
    result.clear()
    assert catalog.find_by_category(ClassroomCategory.COMPUTER) == [lab, another_lab]
    assert catalog.find_by_category(ClassroomCategory.LABORATORY) == []
    assert catalog.find_by_name("кОМПЬЮТЕРНЫЙ кЛАСС") == [lab]


def test_iteration_follows_insertion_order():
    lecture, lab, seminar = make_classrooms()
    catalog = Catalog()
    for room in (seminar, lecture, lab):
        catalog.add(room)

    assert list(catalog) == [seminar, lecture, lab]
    catalog.remove(lecture.id)
    assert list(catalog) == [seminar, lab]


def test_json_round_trip():
    classrooms = make_classrooms()
    catalog = Catalog()
    for room in classrooms:
        catalog.add(room)

    with TemporaryDirectory() as directory:
        path = Path(directory) / "data" / "catalog.json"
        save_catalog(catalog, path)
        restored = load_catalog(path)
        document = json.loads(path.read_text(encoding="utf-8"))

    assert document["format_version"] == FORMAT_VERSION
    assert list(restored) == list(classrooms)


def test_invalid_json_is_rejected():
    with TemporaryDirectory() as directory:
        path = Path(directory) / "catalog.json"
        path.write_text('{"format_version":', encoding="utf-8")

        with pytest.raises(CorruptedFileError):
            load_catalog(path)


def test_unknown_format_version_is_rejected():
    with TemporaryDirectory() as directory:
        path = Path(directory) / "catalog.json"
        document = {"format_version": 999, "classrooms": []}
        path.write_text(json.dumps(document), encoding="utf-8")

        with pytest.raises(UnsupportedFileVersionError):
            load_catalog(path)


def test_failed_load_keeps_existing_catalog():
    lecture, lab, seminar = make_classrooms()
    existing = Catalog()
    existing.add(lecture)

    incoming = Catalog()
    incoming.add(lab)
    incoming.add(seminar)
    with TemporaryDirectory() as directory:
        path = Path(directory) / "catalog.json"
        save_catalog(incoming, path)
        document = json.loads(path.read_text(encoding="utf-8"))
        document["classrooms"][1]["capacity"] = 0
        path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")

        with pytest.raises(CorruptedFileError, match="№2"):
            existing = load_catalog(path)

    assert list(existing) == [lecture]


def test_loads_version_one():
    room, _, _ = make_classrooms()
    document = {
        "format_version": 1,
        "items": [
            {
                "id": room.id,
                "name": room.name,
                "category": room.category.value,
                "date": room.date.isoformat(),
                "capacity": room.capacity,
                "floor": room.floor,
            }
        ],
    }
    with TemporaryDirectory() as directory:
        path = Path(directory) / "catalog-v1.json"
        path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")

        assert list(load_catalog(path)) == [room]
