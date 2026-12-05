import enum

import discord
from discord import app_commands

from jumpedia.domain.enums.concept import Concept
from jumpedia.domain.enums.rank import CommunityRank, MetaRank
from jumpedia.domain.sentinels.unknown import UNKNOWN
from jumpedia.domain.value_objects.list import ListNameStr
from jumpedia.interfaces.discord import ctx
from jumpedia.interfaces.discord.base import BaseDiscordInterface
from jumpedia.interfaces.shared.bindings import user_ref
from jumpedia.interfaces.shared.command import groups
from jumpedia.interfaces.shared.message import formatting, mentionable, messages
from jumpedia.interfaces.shared.message.formatting import F


class UserDiscordInterface(
    BaseDiscordInterface,
    command_group_name=groups.concept_to_command_group_name(Concept.USER, plural=False),
):
    edit_group = groups.create_edit_group()

    MetaRanksEnum = enum.Enum(
        "MetaRanksEnum",
        [(formatting.get_name_of_mentionable(rank), rank.value) for rank in MetaRank]
        + [],
    )

    @edit_group.command(name="meta_rank")
    @ctx.with_context()
    async def edit_meta_rank(
        self, ctx: ctx.CommandContext, user: discord.User, rank: MetaRanksEnum
    ) -> None:
        new_rank = MetaRank(rank.value)

        del rank

        edited = ctx.services.user.edit_meta_rank(user_ref.user_data(user), new_rank)

        await messages.success(
            ctx.interaction,
            t"{F.format(Concept.USER)} {F.format(Concept.META_RANK)} Edited",
            t"The {F.full_mention(edited.before)} has been "
            + (t"demoted" if edited.before.meta_rank > new_rank else t"promoted")
            + t" to the {F.full_mention(new_rank)} successfully!",
        )

    CommunityRanksEnum = enum.Enum(
        "CommunityRanksEnum",
        [
            (formatting.get_name_of_mentionable(rank), rank.value)
            for rank in CommunityRank
        ]
        + [],
    )

    @edit_group.command(name="community_rank")
    @ctx.with_context()
    async def edit_community_rank(
        self, ctx: ctx.CommandContext, user: discord.User, rank: CommunityRanksEnum
    ) -> None:
        new_rank = CommunityRank(rank.value)

        del rank

        edited = ctx.services.member.edit_community_rank(
            user_ref.user_data(user), new_rank
        )

        await messages.success(
            ctx.interaction,
            t"{F.format(Concept.COMMUNITY_RANK)} Edited",
            t"The {F.full_mention(edited.before)} has been "
            + (t"demoted" if edited.before.community_rank > new_rank else t"promoted")
            + t" to the {F.full_mention(new_rank)} successfully!",
        )

    @app_commands.command()
    @ctx.with_context()
    async def info(
        self, ctx: ctx.CommandContext, user: discord.User | None = None
    ) -> None:
        info = ctx.services.member_query.get_user_and_member_info(
            user_ref.user_data(user),
        )

        # We unpack dicts instead of just adding items conditionally because
        # like this we have the exact order we want inline.
        server_rank_optional = (
            {}
            if info.server_rank is UNKNOWN
            else {
                "Server Rank": (mentionable.get_name_of_mentionable(info.server_rank),)
            }
        )
        community_rank_optional = (
            {}
            if info.member_info is None
            else {
                "Community Rank": (
                    mentionable.get_name_of_mentionable(
                        info.member_info.member.community_rank
                    ),
                ),
            }
        )
        selected_list_optional = (
            {}
            if info.member_info is None
            else {
                "Selected List": (
                    ()
                    if info.member_info.selected_list is None
                    else (
                        mentionable.get_name_of_mentionable(
                            info.member_info.selected_list
                        ),
                    )
                ),
            }
        )
        data: dict[str, tuple[str, ...]] = {
            "ID": (str(info.user.user_id),),
            "Name": (str(info.user.name),),
            **server_rank_optional,
            **community_rank_optional,
            "Meta Rank": (mentionable.get_name_of_mentionable(info.user.meta_rank),),
            **selected_list_optional,
        }

        await messages.object_info(
            ctx.interaction,
            info.user if info.member_info is None else info.member_info.member,
            data,
        )

    @edit_group.command(name="selected_list")
    @ctx.with_context()
    async def edit_selected_list(
        self,
        ctx: ctx.CommandContext,
        list_name: str | None = None,
        user: discord.User | None = None,
    ) -> None:
        edited = ctx.services.member.edit_selected_list(
            None if list_name is None else ListNameStr(list_name),
            user_ref.user_data(user),
        )

        await messages.success(
            ctx.interaction,
            t"Selected {F.format(Concept.LIST)} Edited",
            t"The selected {F.format(Concept.LIST)} of the {F.full_mention(edited.before)} has been "
            + (
                t"unset"
                if edited.list_after is None
                else t"set as the {F.full_mention(edited.list_after)}"
            )
            + t" successfully!",
        )
