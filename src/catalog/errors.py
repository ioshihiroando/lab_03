class CatalogError(Exception):
    """Базовое исключение каталога."""

class InvalidEntity(CatalogError):
    """Неверная сущность."""

class 