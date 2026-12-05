import typing as t
from dataclasses import dataclass

from jumpedia.domain.entities.member import MemberEntity
from jumpedia.domain.entities.user import UserEntity
from jumpedia.domain.enums.concept import Concept
from jumpedia.domain.enums.rank import CommunityRank, MetaRank, ServerRank
from jumpedia.domain.errors.business import (
    CannotChangeOwnRank,
    CannotChangeRankOfUserWithEqualOrHigherPower,
    CannotChangeToRankOfEqualOrHigherPower,
    NotAllowed,
    NotInServer,
    UserAlreadyHasRank,
)
from jumpedia.services.contexts import AnyInteractionContextT, DiscordInteractionContext
from jumpedia.services.dtos.user import BasicUserData

# --- Do not dare touching this. You will be banned. --- #
JONIKAUF_ID: t.Final[int] = 679564566769827841


@dataclass(frozen=True, slots=True, eq=False)
class PermissionService:
    _ctx: AnyInteractionContextT

    def ensure_meta_rank(self, required: MetaRank, user: UserEntity | None) -> None:
        user = user or self._ctx.user()
        meta_rank = user.meta_rank

        if meta_rank < required:
            raise NotAllowed(meta_rank, required)

    def ensure_community_rank(
        self, required_community_rank: CommunityRank
    ) -> None:
        if (
            self._ctx.user().meta_rank < MetaRank.ADMINISTRATOR
            and (community_rank := self._ctx.member().community_rank) < required_community_rank
        ):
            raise NotAllowed(community_rank, required_community_rank)

    def ensure_actor_can_act_for_other_members(
        self
    ) -> None:
        self.ensure_community_rank(CommunityRank.MODERATOR)

    def ensure_user_can_set_meta_rank_for_target_user(
        self, *, target_user: UserEntity, meta_rank: MetaRank
    ) -> None:
        actor_user = self._ctx.user()

        # This is so Joni can give himself the Owner Rank.
        # This is the only exception EVER, but really nice to have for development.
        if target_user.user_id == JONIKAUF_ID and actor_user.user_id == JONIKAUF_ID:
            return

        if actor_user == target_user:
            raise CannotChangeOwnRank()

        if actor_user.meta_rank <= target_user.meta_rank:
            raise CannotChangeRankOfUserWithEqualOrHigherPower(
                actor_user.meta_rank, target_user.meta_rank
            )

        if actor_user.meta_rank <= meta_rank:
            raise CannotChangeToRankOfEqualOrHigherPower(
                actor_user.meta_rank, meta_rank
            )

        if target_user.meta_rank == meta_rank:
            raise UserAlreadyHasRank(Concept.USER)

    def ensure_actor_member_can_set_community_rank_for_target_member(
        self,
        *,
        target_member: MemberEntity,
        community_rank: CommunityRank,
    ) -> None:
        actor_member = self._ctx.member()

        if actor_member == target_member:
            raise CannotChangeOwnRank()

        actor_user = self._ctx.user()

        # Meta Admins are more powerful
        if actor_user.meta_rank < MetaRank.ADMINISTRATOR:
            if actor_member.community_rank <= target_member.community_rank:
                raise CannotChangeRankOfUserWithEqualOrHigherPower(
                    actor_member.community_rank, target_member.community_rank
                )

            if actor_member.community_rank <= community_rank:
                raise CannotChangeToRankOfEqualOrHigherPower(
                    actor_member.community_rank, community_rank
                )

        if target_member.community_rank == community_rank:
            raise UserAlreadyHasRank(Concept.MEMBER)


class ServerPermissionService:
    _ctx: DiscordInteractionContext

    def ensure_server_rank(self, *, required_server_rank: ServerRank) -> None:
        server_rank = self._ctx._server_rank

        if (
            self._ctx._user.meta_rank < MetaRank.ADMINISTRATOR
            and server_rank < required_server_rank
        ):
            raise NotAllowed(server_rank, required_server_rank)