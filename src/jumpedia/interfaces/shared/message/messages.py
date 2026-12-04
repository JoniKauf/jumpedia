import asyncio
import enum
import itertools
import logging
import typing as t
from string.templatelib import Template

import discord

from jumpedia.domain.errors.business import PasteApiUnreachable
from jumpedia.domain.value_objects.file_line import FileLine
from jumpedia.domain.value_objects.string import Str
from jumpedia.infrastructure import paste
from jumpedia.interfaces.shared.message import formatting, layout, views
from jumpedia.interfaces.shared.message.formattable import FormattableT
from jumpedia.interfaces.shared.message.formatting import F, mentionable_to_formattable
from jumpedia.interfaces.shared.message.layout import Status
from jumpedia.interfaces.shared.message.mentionable import MentionableT

logger = logging.getLogger(__name__)


class SendKwargsT(t.TypedDict):
    ephemeral: t.NotRequired[bool]
    suppress_embeds: t.NotRequired[bool]


async def error(
    interaction: discord.Interaction,
    header: Template,
    body: Template,
    documentation: t.Sequence[str] = (),
    warning: bool = False,
    send_kwargs: SendKwargsT = {},
    file_line: FileLine | None = None,
) -> None:
    file_line_text: str = ""

    if file_line is not None:
        # A warning would look harmless, but the line stopped the whole bulk.
        warning = False

        of_file = (
            ""
            if file_line.option_name is None
            else f" of {formatting.embed(file_line.option_name)}"
        )
        file_line_text = f"\n\nLine {file_line.index + 1}{of_file} ({formatting.embed(formatting.shorten(file_line.text))}) failed!"

    header = header + (t"" if warning else t" Error")
    body = Template(
        *body,
        "".join(f"\n- {doc}" for doc in documentation),
        file_line_text,
    )
    status = Status.WARNING if warning else Status.ERROR

    await interaction.followup.send(layout.layout(header, body, status), **send_kwargs)


async def success(
    interaction: discord.Interaction,
    header: Template,
    body: Template,
    send_kwargs: SendKwargsT | None = None,
) -> None:
    await interaction.followup.send(
        layout.layout(header, body, Status.SUCCESS), **(send_kwargs or {})
    )


async def warning(
    interaction: discord.Interaction,
    header: Template,
    body: Template,
    send_kwargs: SendKwargsT | None = None,
) -> None:
    await interaction.followup.send(
        layout.layout(header, body, Status.WARNING), **(send_kwargs or {})
    )


async def info(
    interaction: discord.Interaction,
    header: Template,
    body: Template,
    send_kwargs: SendKwargsT | None = None,
) -> None:
    await interaction.followup.send(
        layout.layout(header, body, Status.INFO), **(send_kwargs or {})
    )


async def object_info(
    interaction: discord.Interaction,
    mentionable: MentionableT,
    data: t.Mapping[str, tuple[str, ...]],
) -> None:
    try:
        link = paste.create_and_get_link(
            tuple(data),
            (
                ((elem,) for elem in row)
                for row in itertools.zip_longest(*data.values(), fillvalue="")
            ),
        )
    except Exception:
        raise PasteApiUnreachable(Str("paste"))

    await info(
        interaction,
        t"{F.format(mentionable_to_formattable(mentionable))} Info",
        t"Here is the info for the {F.full_mention(mentionable)}:\n{F.raw(link)}",
        {"suppress_embeds": True},
    )


async def object_browse(
    interaction: discord.Interaction,
    formattable: FormattableT,
    data: t.Mapping[str, tuple[tuple[str, ...], ...]],
) -> None:
    header = t"{F.format(formattable, plural=True)} Browsed"

    if all(len(values) == 0 for values in data.values()):
        return await info(
            interaction,
            header,
            t"No {F.format(formattable)} with the specified criteria could be found!",
        )

    logger.info("Creating pastees async...")
    try:
        link = paste.create_and_get_link(tuple(data), zip(*data.values(), strict=True))
    except Exception as e:
        raise PasteApiUnreachable(Str("paste"))

    count: int = len(
        next(iter(data.values()))
    )  # Count length of first value in the mapping

    plural: bool = count != 1

    logger.info("Sending browse pastees...")
    await info(
        interaction,
        header,
        t"A total of {F.string(str(count), embedded=False)} {F.format(formattable, plural=plural)} {F.raw("were" if plural else "was")} found with the specified criteria:\n{F.raw(link)}",
        {"suppress_embeds": True},
    )


async def object_created(
    interaction: discord.Interaction,
    mentionable: MentionableT,
) -> None:
    await success(
        interaction,
        t"{F.format(mentionable_to_formattable(mentionable))} Created",
        t"The {F.full_mention(mentionable)} has been created successfully!",
    )


async def object_name_edited(
    interaction: discord.Interaction,
    formattable: FormattableT,
    before: Str,
    after: Str,
) -> None:
    await success(
        interaction,
        t"{F.format(formattable)} Renamed",
        t"The {F.format(formattable)} {F.string(str(before))} has been renamed to {F.string(str(after))} successfully!",
    )


async def object_aliases_edited(
    interaction: discord.Interaction, mentionable: MentionableT
) -> None:
    await success(
        interaction,
        t"{F.format(mentionable_to_formattable(mentionable))} Renamed",
        t"The aliases of the {F.full_mention(mentionable)} have been edited successfully!\n",
    )


async def nuke_object_on_confirmation(
    interaction: discord.Interaction,
    *,
    to_nuke: MentionableT,
    parent: MentionableT | None,
    consequences: Template,
    execute: t.Callable[[], None],
) -> None:
    TIMEOUT: t.Final[int] = 60

    of_parent_text = t"" if parent is None else t" of the {F.full_mention(parent)}"

    # TODO: Possibly commit with ctx.commit() and then prepare once again, to make sure
    # no changes happened between the user using the command and accepting the nuke itself.
    # This is done in bulk commands already, just not here. Generally implement this into
    # views.
    view = views.DangerousConfirmView(
        user=interaction.user,
        on_confirm=execute,
        success_text=layout.layout(
            t"{F.format(mentionable_to_formattable(to_nuke))} Deleted",
            t"The {F.full_mention(to_nuke)}"
            + of_parent_text
            + t" has been deleted (nuked) successfully! 💣",
            Status.SUCCESS,
        ),
        cancel_text=layout.layout(
            t"{F.format(mentionable_to_formattable(to_nuke))} Deletion Aborted",
            t"The deletion (nuking) of the {F.full_mention(to_nuke)} has been aborted successfully!\nNothing changed.",
            Status.WARNING,
        ),
        timeout=TIMEOUT,
    )

    view._message = await interaction.followup.send(
        layout.layout(
            t"Confirm {F.format(mentionable_to_formattable(to_nuke))} Deletion",
            t"Are you sure you want to delete (nuke) the {F.full_mention(to_nuke)}"
            + of_parent_text
            + t"?\n\n"
            + consequences
            + t"\n\n### This action cannot be undone!"
            + t"\n\nThis interaction will timeout after {F.raw(str(TIMEOUT))} seconds!",
            Status.WARNING,
        ),
        view=view,
        wait=True,
    )

    # If we don't wait, as soon as we send the message for confirmation we leave and
    # ultimately commit. We want to wait until the interaction is finished though!
    await view.wait()


async def bulk_confirmation(
    interaction: discord.Interaction, body: Template
) -> discord.WebhookMessage | None:
    """Returns the confirmation message if confirmed, so it can become the success message."""

    TIMEOUT: t.Final[int] = 60

    view = views.ConfirmView(
        user=interaction.user,
        cancel_text=layout.layout(
            t"Bulk Aborted",
            t"The bulk has been aborted successfully!\nNothing changed.",
            Status.WARNING,
        ),
        timeout=TIMEOUT,
    )

    message = await interaction.followup.send(
        layout.layout(
            t"Confirm Bulk",
            body
            + t"\n\nNothing is executed until you confirm."
            + t"\n\nThis interaction will timeout after {F.raw(str(TIMEOUT))} seconds!",
            Status.WARNING,
        ),
        view=view,
        wait=True,
    )

    view._message = message

    # Waiting keeps the command from going on before the user decides.
    await view.wait()

    return message if view.confirmed else None


async def bulk_success(
    message: discord.WebhookMessage, header: Template, body: Template
) -> None:
    await message.edit(content=layout.layout(header, body, Status.SUCCESS))
