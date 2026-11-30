import typing as t
from dataclasses import dataclass

import discord

from jumpedia.domain.errors.business import (
    BusinessError,
    FileLineCountsDiffer,
    FileLineError,
    NoLinesInFile,
)
from jumpedia.domain.value_objects.string import Str
from jumpedia.interfaces.bindings import attachment
from jumpedia.interfaces.dsls.core.errors.base import DslError
from jumpedia.services.dtos.bulk import BulkLine

# Every file stands for one option of the normal command, and every line of it is
# read exactly like that option. Line n of every file belongs to the same command.


@dataclass(frozen=True, slots=True)
class Column[T]:
    option_name: str
    texts: tuple[str, ...]
    values: tuple[T, ...]


async def column[T](
    option_name: str, file: discord.Attachment, read_line: t.Callable[[str], T]
) -> Column[T]:
    return _column(option_name, (await attachment.text(file)).splitlines(), read_line)


async def optional_column[T, D](
    option_name: str,
    file: discord.Attachment | None,
    read_line: t.Callable[[str], T],
    default: D,
    like: Column[t.Any],
) -> Column[T | D]:
    """For an optional option: a left out file, an empty line or a missing line at the
    end means the default, like a left out option. More lines than `like` still fail.
    """

    if file is None:
        return Column("", (), (default,) * len(like.values))

    lines = (await attachment.text(file)).splitlines()
    lines += [""] * (len(like.values) - len(lines))

    return _column(
        option_name, lines, lambda line: read_line(line) if line else default
    )


def _column[T](
    option_name: str, lines: t.Sequence[str], read_line: t.Callable[[str], T]
) -> Column[T]:
    texts = tuple(line.strip() for line in lines)

    if not texts:
        raise NoLinesInFile(option_name)

    values: list[T] = []

    for index, text in enumerate(texts):
        try:
            values.append(read_line(text))
        except (BusinessError, DslError) as e:
            raise FileLineError(e, index, Str(text), option_name) from e

    return Column(option_name, texts, tuple(values))


@t.overload
def rows[A, B](a: Column[A], b: Column[B], /) -> tuple[BulkLine[A, B], ...]: ...


@t.overload
def rows[A, B, C](
    a: Column[A], b: Column[B], c: Column[C], /
) -> tuple[BulkLine[A, B, C], ...]: ...


@t.overload
def rows[A, B, C, D](
    a: Column[A], b: Column[B], c: Column[C], d: Column[D], /
) -> tuple[BulkLine[A, B, C, D], ...]: ...


def rows(column: Column[t.Any], /, *columns: Column[t.Any]) -> tuple[BulkLine[*tuple[t.Any, ...]], ...]:
    """Line n of every file becomes one line. The first file names the line in errors."""

    columns = (column, *columns)

    files = tuple(c for c in columns if c.option_name)

    if len({len(c.values) for c in files}) > 1:
        raise FileLineCountsDiffer(tuple((c.option_name, len(c.values)) for c in files))

    return tuple(
        BulkLine((index, text), tuple(values))
        for index, (text, *values) in enumerate(
            zip(column.texts, *(c.values for c in columns), strict=True)
        )
    )
