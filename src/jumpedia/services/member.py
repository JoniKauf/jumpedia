from dataclasses import dataclass
import typing as t
from jumpedia.domain.entities.community import CommunityEntity
from jumpedia.domain.entities.list import ListEntity
from jumpedia.domain.entities.member import MemberEntity
from jumpedia.domain.entities.user import UserEntity
from jumpedia.domain.enums.rank import CommunityRank, MetaRank, ServerRank
from jumpedia.domain.sentinels.default import CTX_DEFAULT
from jumpedia.domain.sentinels.unknown import UNKNOWN
from jumpedia.domain.typing.community import CommunityID
from jumpedia.domain.value_objects.community import CommunityNameStr
from jumpedia.domain.value_objects.list import ListNameStr
from jumpedia.repositories.community import CommunityRepository
from jumpedia.repositories.dtos.member import MemberInsert
from jumpedia.repositories.dtos.user import UserInsert
from jumpedia.repositories.list import ListRepository

lazy from jumpedia.repositories.member import MemberRepository
lazy from jumpedia.services.community import CommunityAccessService
lazy from jumpedia.services.contexts import (
    AnyInteractionContextT,
    ApiInteractionContext,
    DiscordInteractionContext,
)
from jumpedia.services.dtos.member import (
    CommunityRankEdited,
    BasicMemberData,
    MemberData,
    MemberInfo,
    SelectedListEdited,
    UserAndMemberInfo,
)
from jumpedia.services.dtos.user import BasicUserData, UserData

lazy from jumpedia.services.internal.permission import PermissionService
from jumpedia.services.list import ListAccessService

lazy from jumpedia.services.user import UserExistenceService


@dataclass(frozen=True, slots=True, eq=False)
class MemberService:
    _ctx: AnyInteractionContextT
    _member_repository: MemberRepository

    _list_access_service: ListAccessService
    _member_access_service: MemberAccessService
    _member_existence_service: MemberExistenceService
    _permission_service: PermissionService
    _user_existence_service: UserExistenceService

    def edit_community_rank(
        self,
        user: BasicUserData,
        community_rank: CommunityRank,
    ) -> CommunityRankEdited:
        target_member = self._member_existence_service.get_or_create(
            MemberData(user, self._ctx.community().community_id)
        )
        self._permission_service.ensure_actor_member_can_set_community_rank_for_target_member(
            target_member=target_member,
            community_rank=community_rank,
        )

        updated_member = self._member_repository.update_community_rank(
            target_member.member_id, community_rank
        )

        return CommunityRankEdited(target_member, updated_member)

    def edit_selected_list(
        self, list_name: ListNameStr | None, user: BasicUserData | CTX_DEFAULT
    ) -> SelectedListEdited:
        lst: ListEntity | None

        if list_name is None:
            lst = None
        else:
            _, lst = self._list_access_service.get_convenient(CTX_DEFAULT, list_name)

        target_member = self._member_access_service.get_target_member_if_actor_member_is_permitted_to_act_for_others(
            user
        )

        updated_member = self._member_repository.update_selected_list(
            target_member.member_id,
            None if lst is None else lst.list_id,
        )

        return SelectedListEdited(target_member, updated_member, lst)


@dataclass(frozen=True, slots=True, eq=False)
class MemberQueryService:
    _ctx: AnyInteractionContextT

    _community_repository: CommunityRepository
    _list_repository: ListRepository
    _member_repository: MemberRepository

    _member_existence_service: MemberExistenceService
    _user_existence_service: UserExistenceService

    def get_user_and_member_info(
        self, user: BasicUserData | CTX_DEFAULT
    ) -> UserAndMemberInfo:
        user_entity = (
            self._ctx.user()
            if user is CTX_DEFAULT
            else self._user_existence_service.get_or_create(
                UserData(user.user_id, user.user_name)
            )
        )

        del user

        server_rank: ServerRank | UNKNOWN = (
            UNKNOWN
            if not isinstance(self._ctx, DiscordInteractionContext)
            else self._ctx.server_rank()
        )

        community_entity = self._ctx.community(optional=True)

        member_info: MemberInfo | None = None

        if community_entity is not None:
            member_entity = self._member_existence_service.get_or_create(
                MemberData(
                    UserData(
                        user_entity.user_id, user_entity.name, user_entity.meta_rank
                    ),
                    community_entity.community_id,
                )
            )

            selected_list = (
                None
                if member_entity.selected_list_id is None
                else self._list_repository.get_by_id(member_entity.selected_list_id)
            )
            member_info = MemberInfo(member_entity, selected_list)

        return UserAndMemberInfo(
            user_entity,
            server_rank,
            member_info,
        )


@dataclass(frozen=True, slots=True, eq=False)
class MemberAccessService:
    _ctx: AnyInteractionContextT

    _member_existence_service: MemberExistenceService
    _permission_service: PermissionService

    def get_target_member_if_actor_member_is_permitted_to_act_for_others(
        self, target_user: BasicUserData | CTX_DEFAULT
    ) -> MemberEntity:
        # Target user is actor
        if (
            target_user is CTX_DEFAULT
            or target_user.user_id == self._ctx.user().user_id
        ):
            return self._ctx.member()

        # Create users eagerly
        self._ctx.user()

        self._permission_service.ensure_actor_can_act_for_other_members()

        return self._member_existence_service.get_or_create(
            MemberData(target_user, self._ctx.community().community_id)
        )


@dataclass(frozen=True, slots=True, eq=False)
class MemberExistenceService:
    _member_repository: MemberRepository

    def get_or_create(
        self,
        member: MemberData,
        *,
        overwrite_rank: bool = False,
        overwrite_selected_list: bool = False,
    ) -> MemberEntity:
        existing = self._member_repository.get_by_user_id_and_community_id(
            member.user.user_id, member.community_id
        )

        if existing is None:
            return self._member_repository.create(
                MemberInsert(member.user.user_id, member.community_id, member.community_rank, member.selected_list_id)
            )

        if not overwrite_rank and not overwrite_selected_list:
            return existing

        new = MemberEntity(
            (existing.member_id,),
            existing.user_id,
            existing.community_id,
            member.community_rank if overwrite_rank else existing.community_rank,
            (
                member.selected_list_id
                if overwrite_selected_list
                else existing.selected_list_id
            ),
        )

        del existing

        return self._member_repository.update(new)
