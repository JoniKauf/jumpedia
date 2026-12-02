import typing as t
from contextlib import contextmanager

from jumpedia.domain.errors.business import BusinessError, FileLineError
from jumpedia.domain.value_objects.string import Str
from jumpedia.services.dtos.bulk import BulkLine


@contextmanager
def blame(line: BulkLine[*tuple[t.Any, ...]]) -> t.Generator[None, None, None]:
    """Business errors raised inside are shown as errors of this line."""

    index, text = line.file_line

    try:
        yield
    except BusinessError as e:
        raise FileLineError(e, index, Str(text)) from e
