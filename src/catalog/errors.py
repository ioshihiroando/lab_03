class CatalogError(Exception):
    """ Базовое исключение пакета. """
    pass


class InvalidItemError(CatalogError):
    """ Неверная сущность. """
    pass


class DuplicateIdError(CatalogError):
    """ ID уже содержится в каталоге. """
    pass


class ItemNotFoundError(CatalogError):
    """ Объект не найден. """
    pass


class UnsupportedFileVersionError(CatalogError):
    """ Неподдерживаемая версия файла JSON. """
    pass


class CorruptedFileError(CatalogError):
    """ Повреждённый файл. """
    pass