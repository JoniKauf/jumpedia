from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BulkLine[*T]:
    # Index and text of the line of the file, shown if the line fails.
    file_line: tuple[int, str]
    value: tuple[*T]
