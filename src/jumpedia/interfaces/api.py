import discord
from discord import app_commands

from jumpedia.domain.enums.concept import Concept
from jumpedia.domain.value_objects.community import CommunityNameStr
from jumpedia.interfaces.base import BaseInterface
from jumpedia.interfaces.bindings import user_ref
from jumpedia.interfaces.command import cogs
from jumpedia.interfaces.decorators.with_context import CommandContext, with_context
from jumpedia.interfaces.message import messages
from jumpedia.interfaces.message.formatting import F


class ApiInterface(
    BaseInterface,
    group_name=cogs.cog_concept_to_group_name(Concept.API, plural=False),
):
    key_group = app_commands.Group(name="key", description="...")

    @key_group.command(name="create")
    @with_context(ephemeral=True)
    async def key_create(
        self, ctx: CommandContext, community_name: str, user: discord.User
    ) -> None:
        member, api_key = ctx.services.api.create_key(
            CommunityNameStr(community_name), user_ref.user_ref(user)
        )

        await messages.success(
            ctx.interaction,
            t"{F.format(Concept.API_KEY)} Created",
            t"The {F.format(Concept.API_KEY)} of the {F.full_mention(member)} is {F.string(api_key.value, short=False)}\n"
            + t"It will not be shown again!",
        )

    @key_group.command(name="nuke")
    @with_context(ephemeral=True)
    async def key_nuke(
        self, ctx: CommandContext, community_name: str, user: discord.User
    ) -> None:
        member = ctx.services.api.delete_key(
            CommunityNameStr(community_name), user_ref.user_ref(user)
        )

        await messages.success(
            ctx.interaction,
            t"{F.format(Concept.API_KEY)} Deleted",
            t"The {F.format(Concept.API_KEY)} of the {F.full_mention(member)} has been deleted (nuked) successfully! 💣",
        )
