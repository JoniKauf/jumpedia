import typing as t
from dataclasses import dataclass, replace

import discord

from jumpedia.domain.errors.business import (
    BusinessError,
    FileLineCountsDiffer,
    FileLineError,
    FileNotUtf8,
    FileTooBig,
    NoLinesInFile,
)
from jumpedia.domain.value_objects.string import Str
from jumpedia.interfaces.shared.bindings import attachment
from jumpedia.interfaces.shared.dsls.core.errors.base import DslError
from jumpedia.services.dtos.bulk import BulkLine

# Every file stands for one option of the normal command, and every line of it is
# read exactly like that option. Line n of every file belongs to the same command.


@dataclass(frozen=True, slots=True)
class Column[T]:
    option_name: str
    texts: tuple[str, ...]
    values: tuple[T, ...]


async def column[T](
    option_name: str,
    file: discord.Attachment,
    read_line: t.Callable[[str], T],
    like: Column[t.Any] | None = None,
) -> Column[T]:
    """Without `like` it is the first file, which decides how many lines there are."""

    return _column(option_name, await _lines(option_name, file, like), read_line)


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
        return Column(option_name, (), (default,) * len(like.values))

    lines = await _lines(option_name, file, like)
    lines += [""] * (len(like.values) - len(lines))

    return _column(
        option_name, lines, lambda line: read_line(line) if line else default
    )


async def _lines(
    option_name: str, file: discord.Attachment, like: Column[t.Any] | None
) -> list[str]:
    """Empty lines at the end are left out, but only past the line count of `like`,
    so an empty last line that belongs to a task still counts.
    """

    try:
        text = await attachment.text(file)
    except (FileTooBig, FileNotUtf8) as e:
        raise replace(e, option_name=option_name) from e

    lines = text.splitlines()
    count: int = 0 if like is None else len(like.values)

    # Editors show a line break at the very end as one more, empty line. It only
    # counts as the last line of a task if exactly that line is missing, so a file
    # that is shorter than that still fails with its line count.
    if text.endswith(("\n", "\r")) and len(lines) + 1 == count:
        lines.append("")

    while len(lines) > count and not lines[-1].strip():
        lines.pop()

    return lines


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


def rows(
    column: Column[t.Any], /, *columns: Column[t.Any]
) -> tuple[BulkLine[*tuple[t.Any, ...]], ...]:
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
