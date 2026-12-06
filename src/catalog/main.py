import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from .catalog import Catalog
from .errors import ItemNotFoundError
from .models import Classroom, ClassroomCategory
from .storage import classroom_to_dict, load_catalog, save_catalog


def make_demo_catalog() -> Catalog:
    catalog = Catalog()
    date = datetime(2026, 9, 1, 9, 30)
    catalog.add(
        Classroom("lecture-hall", "Лекционная аудитория", ClassroomCategory.LECTURE, date, 60, 1)
    )
    catalog.add(
        Classroom("computer-lab", "Компьютерный класс", ClassroomCategory.COMPUTER, date, 24, 2)
    )
    catalog.add(
        Classroom(
            "computer-lab-east", "Второй компьютерный класс",
            ClassroomCategory.COMPUTER,
            date,
            20,
            2
        )
    )
    return catalog


def demo_basic_catalog() -> None:
    catalog = make_demo_catalog()
    print(f"Аудиторий в каталоге: {len(catalog)}")
    for room in catalog:
        print(f"{room.id} — {room.name} (вместимость {room.capacity})")

    query = "КОМПЬЮТЕРНЫЙ КЛАСС"
    print(f"\nРезультаты поиска по запросу «{query}»:")
    for room in catalog.find_by_name(query):
        print(f"{room.name}, этаж {room.floor}")


def demo_category_index() -> None:
    catalog = make_demo_catalog()
    category = ClassroomCategory.COMPUTER

    print("\nИндекс по категории")
    print("Компьютерные классы:", [room.id for room in catalog.find_by_category(category)])
    catalog.remove("computer-lab")
    print("После удаления:", [room.id for room in catalog.find_by_category(category)])


def demo_undo() -> None:
    catalog = make_demo_catalog()
    catalog.remove("computer-lab")

    print("\nОтмена последней операции")
    print("После удаления:", [room.id for room in catalog])
    catalog.undo()
    print("После отмены:", [room.id for room in catalog])


def demo_read_only_view() -> None:
    catalog = make_demo_catalog()
    view = catalog.read_only_view()
    room = view.get("computer-lab")
    renamed = replace(room, name="Новое имя")

    print("\nПредставление только для чтения")
    print(f"Имя у нового объекта: {renamed.name}")
    print(f"Имя в каталоге: {catalog.get(room.id).name}")
    print(f"Аудиторий в представлении до удаления: {len(view)}")
    catalog.remove(room.id)
    print(f"Аудиторий в том же представлении после удаления: {len(view)}")


def demo_format_migration() -> None:
    catalog = make_demo_catalog()
    old_document = {
        "format_version": 1,
        "items": [classroom_to_dict(room) for room in catalog],
    }

    with TemporaryDirectory() as directory:
        old_path = Path(directory) / "catalog-v1.json"
        new_path = Path(directory) / "catalog-v2.json"
        old_path.write_text(json.dumps(old_document, ensure_ascii=False), encoding="utf-8")
        migrated_catalog = load_catalog(old_path)
        save_catalog(migrated_catalog, new_path)
        new_document = json.loads(new_path.read_text(encoding="utf-8"))

    print("\nМиграция JSON с версии 1 на версию 2")
    print(f"До миграции: версия {old_document['format_version']}, поле items")
    print(f"После сохранения: версия {new_document['format_version']}, поле classrooms")
    print(f"Аудиторий после миграции: {len(migrated_catalog)}")


def demo_transaction() -> None:
    catalog = make_demo_catalog()

    print("\nТранзакция с откатом")
    print("До транзакции:", [room.id for room in catalog])
    try:
        with catalog.transaction() as tx:
            tx.remove("computer-lab")
            print("Внутри транзакции:", [room.id for room in tx])
            tx.remove("missing-room")
    except ItemNotFoundError as error:
        print(f"Ошибка вызвала откат: {error}")
    print("После отката:", [room.id for room in catalog])

    with catalog.transaction() as tx:
        tx.remove("computer-lab")
    print("После успешной транзакции:", [room.id for room in catalog])


def demo_version_history() -> None:
    catalog = make_demo_catalog()
    previous_version = catalog.version
    catalog.remove("computer-lab")
    snapshot = catalog.at_version(previous_version)

    print("\nИстория версий каталога")
    print(f"Версия {catalog.version}:", [room.id for room in catalog])
    print(f"Версия {previous_version}:", [room.id for room in snapshot])


if __name__ == "__main__":
    demo_basic_catalog()
    demo_category_index()
    demo_undo()
    demo_read_only_view()
    demo_format_migration()
    demo_transaction()
    demo_version_history()
