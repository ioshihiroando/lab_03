from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from .errors import InvalidItemError


class ClassroomCategory(StrEnum):
    LECTURE = 'lecture'
    SEMINAR = 'seminar'
    COMPUTER = 'computer'
    LABORATORY = 'laboratory'
    ASSEMBLY = 'assembly'


@dataclass(frozen=True)
class Classroom:
    id: str
    name: str
    category: ClassroomCategory
    date: datetime
    capacity: int
    floor: int

    def validate(self) -> None:
        if type(self.capacity) is int:
            if self.capacity <= 0:
                raise InvalidItemError(
                    'Вместимость аудитории должна быть положительным целым числом.'
                )
        else:
            raise InvalidItemError('Вместимость аудитории должна быть положительным целым числом.')

        if type(self.id) is str:
            if self.id.strip() == "":
                raise InvalidItemError('ID аудитории должен быть непустой строкой.')
        else:
            raise InvalidItemError('ID аудитории должен быть непустой строкой.')

        if type(self.name) is str:
            if self.name.strip() == "":
                raise InvalidItemError('Имя аудитории должно быть непустой строкой.')
        else:
            raise InvalidItemError('Имя аудитории должно быть непустой строкой.')

        if type(self.category) is not ClassroomCategory:
            raise InvalidItemError('Неизвестная категория аудитории')

        if type(self.date) is not datetime:
            raise InvalidItemError('Дата должна быть объектом datetime')

        if type(self.floor) is int:
            if self.floor <= 0:
                raise InvalidItemError('Этаж аудитории должен быть положительным целым числом')
        else:
            raise InvalidItemError('Этаж аудитории должен быть положительным целым числом')

    def __post_init__(self) -> None:
        self.validate()

