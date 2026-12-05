from string.templatelib import Template

from discord import app_commands

from jumpedia.domain.enums.concept import Concept
from jumpedia.domain.value_objects.list import ListNameStr
from jumpedia.interfaces.discord import ctx
from jumpedia.interfaces.discord.base import BaseDiscordInterface
from jumpedia.interfaces.shared.command import groups
from jumpedia.interfaces.shared.message import messages
from jumpedia.interfaces.shared.message.formatting import F


class ListDiscordInterface(
    BaseDiscordInterface,
    command_group_name=groups.concept_to_command_group_name(Concept.LIST, plural=False),
):
    edit_group = groups.create_edit_group()

    @app_commands.command()
    @ctx.with_context()
    async def info(self, ctx: ctx.CommandContext, list_name: str) -> None:
        info = ctx.services.list_query.get_info(ListNameStr(list_name))

        data: dict[str, tuple[str, ...]] = {
            "Name": (str(info.list.name),),
            "Is Default Selected List": (
                "True" if info.is_default_selected_list else "False",
            ),
            "Attributes": tuple(str(attr.name) for attr in info.attributes),
            "Task Count": (str(info.task_count),),
        }

        await messages.object_info(ctx.interaction, info.list, data)

    @app_commands.command()
    @ctx.with_context()
    async def create(self, ctx: ctx.CommandContext, list_name: str) -> None:
        lst = ctx.services.list.create(ListNameStr(list_name))

        await messages.object_created(ctx.interaction, lst)

    @app_commands.command()
    @ctx.with_context()
    async def nuke(self, ctx: ctx.CommandContext, list_name: str) -> None:
        prepared, community, lst = ctx.services.list_prepare.delete(
            ListNameStr(list_name)
        )

        consequences: Template = (
            t"All {F.format(Concept.TASK, plural=True)} and {F.format(Concept.ATTRIBUTE, plural=True)} of this specific {F.format(Concept.LIST)} will be deleted! This also includes their sub-data like fields, user fields, collections and more!"
        )

        await messages.nuke_object_on_confirmation(
            ctx.interaction,
            to_nuke=lst,
            parent=community,
            consequences=consequences,
            execute=lambda: ctx.services.list.delete(prepared),
        )

    @edit_group.command(name="name")
    @ctx.with_context()
    async def edit_name(
        self, ctx: ctx.CommandContext, list_name: str, new_list_name: str
    ) -> None:
        after = ListNameStr(new_list_name)
        before = ctx.services.list.edit_name(ListNameStr(list_name), after)

        await messages.object_name_edited(ctx.interaction, Concept.LIST, before, after)


class ListsDiscordInterface(
    BaseDiscordInterface,
    command_group_name=groups.concept_to_command_group_name(Concept.LIST, plural=True),
):
    @app_commands.command()
    @ctx.with_context()
    async def browse(self, ctx: ctx.CommandContext) -> None:
        summaries = ctx.services.list_query.get_summaries()

        data: dict[str, tuple[tuple[str, ...], ...]] = {
            "Name": tuple((str(summary.name),) for summary in summaries),
            "Is Default Selected List": (
                tuple(
                    ("True" if summary.is_default_selected_list else "False",)
                    for summary in summaries
                )
            ),
            "Attributes": tuple(
                tuple(str(attr.name) for attr in summary.attributes)
                for summary in summaries
            ),
            "Task Count": tuple((str(summary.task_count),) for summary in summaries),
        }

        await messages.object_browse(ctx.interaction, Concept.LIST, data)
