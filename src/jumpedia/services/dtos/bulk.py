import typing as t
from contextlib import contextmanager
from dataclasses import dataclass

from jumpedia.domain.errors.business import BusinessError, FileLineError
from jumpedia.domain.value_objects.string import Str


@dataclass(frozen=True, slots=True)
class BulkLine[T]:
    # Index and text of the line of the file, shown if the line fails.
    file_line: tuple[int, str]
    value: T

    @contextmanager
    def blame(self) -> t.Generator[None, None, None]:
        """Business errors raised inside are shown as errors of this line."""

        index, text = self.file_line

        try:
            yield
        except BusinessError as e:
            raise FileLineError(e, index, Str(text)) from e
