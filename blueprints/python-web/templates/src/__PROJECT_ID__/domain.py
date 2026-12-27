"""Record types and validation used by the example service."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Record:
    id: int
    title: str
    notes: str
    updated_at: str


class InvalidRecord(ValueError):
    """Carry field errors back to a caller without exposing storage internals."""

    def __init__(self, fields: dict[str, str]) -> None:
        super().__init__("Correct the highlighted fields.")
        self.fields = fields


class MissingRecord(LookupError):
    """The requested record no longer exists."""


def validate(title: str, notes: str) -> tuple[str, str]:
    """Trim the title and validate bounded, NUL-free Unicode input."""
    title = title.strip()
    errors = {}
    if not 1 <= len(title) <= 120 or "\0" in title:
        errors["title"] = "Enter a title between 1 and 120 characters."
    if len(notes) > 4000 or "\0" in notes:
        errors["notes"] = "Enter up to 4,000 characters without NUL characters."
    if errors:
        raise InvalidRecord(errors)
    return title, notes
