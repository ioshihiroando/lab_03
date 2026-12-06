import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .catalog import Catalog
from .errors import (
    CorruptedFileError,
    DuplicateIdError,
    InvalidItemError,
    UnsupportedFileVersionError,
)
from .models import Classroom, ClassroomCategory

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
CATALOG_PATH = DATA_DIR / "catalog.json"
FORMAT_VERSION = 2


def classroom_to_dict(item: Classroom) -> dict[str, str | int]:
    result = {
        "id": item.id,
        "name": item.name,
        "category": item.category.value,
        "date": item.date.isoformat(),
        "capacity": item.capacity,
        "floor": item.floor
    }

    return result


def save_catalog(catalog: Catalog, path: str | Path = CATALOG_PATH) -> None:
    data = {
        "format_version": FORMAT_VERSION,
        "classrooms": [
            classroom_to_dict(item) for item in catalog
        ]
    }

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def classroom_from_dict(data: dict[str, Any]) -> Classroom:
    return Classroom(
        id=data["id"],
        name=data["name"],
        category=ClassroomCategory(data["category"]),
        date=datetime.fromisoformat(data["date"]),
        capacity=data["capacity"],
        floor=data["floor"],
    )


def migrate_v1_to_v2(data: dict[str, Any]) -> dict[str, Any]:
    items = data.get("items")
    if not isinstance(items, list):
        raise CorruptedFileError("Поле items в версии 1 должно содержать список аудиторий.")
    return {"format_version": 2, "classrooms": items}


def load_catalog(path: str | Path = CATALOG_PATH) -> Catalog:
    """Загрузить каталог из файла."""
    try:
        with Path(path).open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise CorruptedFileError("Не удалось прочитать JSON файл.") from error

    if not isinstance(data, dict):
        raise CorruptedFileError("В файле должен быть JSON-объект.")

    version = data.get("format_version")
    if type(version) is not int:
        raise CorruptedFileError("Поле format_version должно содержать целое число.")
    if version == 1:
        data = migrate_v1_to_v2(data)
    elif version != FORMAT_VERSION:
        raise UnsupportedFileVersionError(f"Версия формата {version} не поддерживается.")

    classrooms = data.get("classrooms")
    if not isinstance(classrooms, list):
        raise CorruptedFileError("Поле classrooms должно содержать список аудиторий.")

    catalog = Catalog()
    for number, item in enumerate(classrooms, start=1):
        if not isinstance(item, dict):
            raise CorruptedFileError(f"Запись №{number} должна быть JSON-объектом.")
        try:
            catalog.add(classroom_from_dict(item))
        except (KeyError, TypeError, ValueError, InvalidItemError, DuplicateIdError) as error:
            raise CorruptedFileError(f"Ошибка в записи №{number}: {error}") from error

    catalog._clear_undo_history()
    catalog._start_version_history()
    return catalog
