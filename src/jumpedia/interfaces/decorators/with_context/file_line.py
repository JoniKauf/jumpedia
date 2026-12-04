from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FileLine:
    index: int
    text: str
    option_name: str | None
