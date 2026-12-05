import discord
from discord import app_commands
from discord.ext import commands

from jumpedia.domain.enums.concept import Concept
from jumpedia.domain.value_objects.community import CommunityNameStr
from jumpedia.interfaces.discord import ctx
from jumpedia.interfaces.discord.base import BaseDiscordInterface
from jumpedia.interfaces.shared.command import groups
from jumpedia.interfaces.shared.message import messages
from jumpedia.interfaces.shared.message.formatting import F


class ServerDiscordInterface(
    BaseDiscordInterface,
    command_group_name=groups.concept_to_command_group_name(
        Concept.SERVER, plural=False
    ),
):
    @app_commands.command()
    @ctx.with_context()
    async def link(
        self,
        ctx: ctx.CommandContext,
        community_name: str,
    ) -> None:
        community_entity = ctx.services.server.link(CommunityNameStr(community_name))

        await messages.success(
            ctx.interaction,
            t"Server Connected",
            t"The {F.format(Concept.SERVER)} was successfully linked to the {F.full_mention(community_entity)}!",
        )

    @app_commands.command()
    @ctx.with_context()
    async def unlink(
        self,
        ctx: ctx.CommandContext,
    ) -> None:
        community_entity = ctx.services.server.unlink()

        await messages.success(
            ctx.interaction,
            t"Server Disconnected",
            t"The {F.format(Concept.SERVER)} was successfully unlinked from the {F.full_mention(community_entity)}!",
        )
