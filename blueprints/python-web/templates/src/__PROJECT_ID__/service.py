"""Record workflows shared by HTTP controllers and tests."""

from .domain import Record, validate
from .repository import Records


class RecordService:
    def __init__(self, records: Records) -> None:
        self.records = records

    def list(self) -> list[Record]:
        return self.records.list()

    def get(self, identifier: int) -> Record:
        return self.records.get(identifier)

    def save(self, title: str, notes: str, identifier: int | None = None) -> int:
        """Validate submitted text and persist it under a new or existing ID."""
        title, notes = validate(title, notes)
        return self.records.save(title, notes, identifier)

    def delete(self, identifier: int) -> None:
        self.records.delete(identifier)
