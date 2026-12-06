from collections.abc import Iterator
from contextlib import contextmanager
from copy import copy

from .errors import DuplicateIdError, InvalidItemError, ItemNotFoundError
from .models import Classroom, ClassroomCategory


class Catalog:
    def __init__(self):
        self._data: dict[str, Classroom] = {}
        self._by_category: dict[ClassroomCategory, dict[str, Classroom]] = {}
        self._undo_history: list[tuple[str, Classroom, int | None]] = []
        self._transaction_starts: list[tuple[int, int]] = []
        self._version_baseline: dict[str, Classroom] = {}
        self._version_changes: list[tuple[str, Classroom | None, int | None]] = []

    def add(self, item: Classroom) -> None:
        if not isinstance(item, Classroom):
            raise InvalidItemError("В каталог можно добавить только объект Classroom.")
        item.validate()
        if item.id in self._data:
            raise DuplicateIdError(f"В каталоге уже существует аудитория с ID {item.id}")
        self._add_to_indexes(item)
        self._undo_history.append((item.id, item, None))
        self._version_changes.append((item.id, copy(item), None))

    def _add_to_indexes(self, item: Classroom) -> None:
        group = self._by_category.setdefault(item.category, {})
        group[item.id] = item
        self._data[item.id] = item

    def get(self, item_id: str) -> Classroom:
        if item_id not in self._data:
            raise ItemNotFoundError(f"В каталоге отсутствует аудитория с ID {item_id}")
        return self._data[item_id]

    def remove(self, item_id: str) -> None:
        item = self.get(item_id)
        position = list(self._data).index(item_id)
        self._delete_from_indexes(item_id, item.category)
        self._undo_history.append((item_id, item, position))
        self._version_changes.append((item_id, None, None))

    def _delete_from_indexes(self, item_id: str, category: ClassroomCategory) -> None:
        group = self._by_category[category]
        del group[item_id]
        if not group:
            del self._by_category[category]
        del self._data[item_id]

    def undo(self) -> bool:
        """Отменить последнее добавление или удаление."""
        start = self._transaction_starts[-1][0] if self._transaction_starts else 0
        if len(self._undo_history) <= start:
            return False

        item_id, item, position = self._undo_history[-1]
        if position is None:
            self._delete_from_indexes(item_id, item.category)
            self._version_changes.append((item_id, None, None))
        else:
            entries = list(self._data.items())
            entries.insert(position, (item_id, item))
            self._data.clear()
            self._data.update(entries)
            self._by_category[item.category] = {
                key: room for key, room in entries if room.category == item.category
            }
            self._version_changes.append((item_id, copy(item), position))

        self._undo_history.pop()
        return True

    def _clear_undo_history(self) -> None:
        if self._transaction_starts:
            raise RuntimeError("Нельзя очистить историю во время транзакции.")
        self._undo_history.clear()

    @property
    def version(self) -> int:
        """Номер последней доступной версии."""
        if self._transaction_starts:
            return self._transaction_starts[0][1]
        return len(self._version_changes)

    def _start_version_history(self) -> None:
        """Сохранить текущее состояние как версию 0."""
        if self._transaction_starts:
            raise RuntimeError("Нельзя начать историю заново во время транзакции.")
        self._version_baseline = {item_id: copy(room) for item_id, room in self._data.items()}
        self._version_changes.clear()

    def at_version(self, version: int) -> "CatalogView":
        """Восстановить указанную версию для чтения."""
        if type(version) is not int or not 0 <= version <= self.version:
            raise ValueError(f"Версия {version} недоступна.")

        rooms = self._version_baseline.copy()
        for index in range(version):
            item_id, room, position = self._version_changes[index]
            if room is None:
                del rooms[item_id]
            elif position is None:
                rooms[item_id] = room
            else:
                entries = list(rooms.items())
                entries.insert(position, (item_id, room))
                rooms = dict(entries)

        snapshot = Catalog()
        for room in rooms.values():
            snapshot._add_to_indexes(room)
        return snapshot.read_only_view()

    @contextmanager
    def transaction(self) -> Iterator["Catalog"]:
        """Откатить операции блока при исключении."""
        undo_start = len(self._undo_history)
        version_start = len(self._version_changes)
        self._transaction_starts.append((undo_start, version_start))
        try:
            yield self
        except BaseException:
            while len(self._undo_history) > undo_start:
                self.undo()
            del self._version_changes[version_start:]
            raise
        finally:
            self._transaction_starts.pop()

    def find_by_category(self, category: ClassroomCategory) -> list[Classroom]:
        group = self._by_category.get(category)
        if group is None:
            return []
        return list(group.values())

    def find_by_name(self, query: str) -> list[Classroom]:
        result = []
        query = query.lower().strip()
        for item in self._data.values():
            if item.name.lower().strip() == query:
                result.append(item)
        return result

    def __len__(self) -> int:
        return len(self._data)

    def __iter__(self) -> Iterator[Classroom]:
        rooms = self._data.values()
        return iter(rooms)

    def __contains__(self, item_id: str) -> bool:
        return item_id in self._data

    def read_only_view(self) -> "CatalogView":
        return CatalogView(self)


class CatalogView:
    """Представление каталога только для чтения."""

    def __init__(self, catalog: Catalog) -> None:
        def get(item_id: str) -> Classroom:
            return copy(catalog.get(item_id))

        def find_by_category(category: ClassroomCategory) -> list[Classroom]:
            return [copy(room) for room in catalog.find_by_category(category)]

        def find_by_name(query: str) -> list[Classroom]:
            return [copy(room) for room in catalog.find_by_name(query)]

        def count_rooms() -> int:
            return len(catalog)

        def iter_rooms() -> Iterator[Classroom]:
            for room in catalog:
                yield copy(room)

        def has_id(item_id: str) -> bool:
            return item_id in catalog

        self.get = get
        self.find_by_category = find_by_category
        self.find_by_name = find_by_name
        self._count_rooms = count_rooms
        self._iter_rooms = iter_rooms
        self._has_id = has_id

    def __len__(self) -> int:
        return self._count_rooms()

    def __iter__(self) -> Iterator[Classroom]:
        return self._iter_rooms()

    def __contains__(self, item_id: str) -> bool:
        return self._has_id(item_id)