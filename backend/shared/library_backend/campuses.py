from typing import Literal, get_args


CampusId = Literal["A", "B", "C"]

CAMPUS_IDS: tuple[str, ...] = get_args(CampusId)


def is_valid_campus_id(value: object) -> bool:
    """Return whether a value is one of the known campus identifiers."""
    return isinstance(value, str) and value in CAMPUS_IDS
