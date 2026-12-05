import discord
from discord import app_commands

from jumpedia.domain.enums.concept import Concept
from jumpedia.domain.value_objects.community import CommunityNameStr
from jumpedia.interfaces.discord import ctx
from jumpedia.interfaces.discord.base import BaseDiscordInterface
from jumpedia.interfaces.shared.bindings import user_ref
from jumpedia.interfaces.shared.command import groups
from jumpedia.interfaces.shared.message import messages
from jumpedia.interfaces.shared.message.formatting import F


class ApiDiscordInterface(
    BaseDiscordInterface,
    command_group_name=groups.concept_to_command_group_name(Concept.API, plural=False),
):
    key_group = app_commands.Group(name="key", description="...")

    @key_group.command(name="create")
    @ctx.with_context(ephemeral=True)
    async def key_create(
        self, ctx: ctx.CommandContext, community_name: str, user: discord.User
    ) -> None:
        member, api_key = ctx.services.api.create_key(
            CommunityNameStr(community_name), user_ref.user_data(user)
        )

        await messages.success(
            ctx.interaction,
            t"{F.format(Concept.API_KEY)} Created",
            t"The {F.format(Concept.API_KEY)} of the {F.full_mention(member)} is {F.string(api_key.key, short=False)}\n"
            + t"It will not be shown again!",
        )

    @key_group.command(name="nuke")
    @ctx.with_context(ephemeral=True)
    async def key_nuke(
        self, ctx: ctx.CommandContext, community_name: str, user: discord.User
    ) -> None:
        member = ctx.services.api.delete_key(
            CommunityNameStr(community_name), user_ref.user_data(user)
        )

        await messages.success(
            ctx.interaction,
            t"{F.format(Concept.API_KEY)} Deleted",
            t"The {F.format(Concept.API_KEY)} of the {F.full_mention(member)} has been deleted (nuked) successfully! 💣",
        )
