from dataclasses import dataclass

from jumpedia.domain.entities.member import MemberEntity
from jumpedia.domain.entities.user import UserEntity
from jumpedia.domain.enums.rank import MetaRank
from jumpedia.domain.errors.business import (
    MemberAlreadyHasApiKey,
    MemberDoesNotHaveApiKey,
)
from jumpedia.domain.typing.user import UserID
from jumpedia.domain.value_objects.api_key import NakedApiKey
from jumpedia.domain.value_objects.community import CommunityNameStr

lazy from jumpedia.repositories.api_key import ApiKeyRepository
from jumpedia.repositories.dtos.api_key import ApiKeyInsert

lazy from jumpedia.services.community import CommunityAccessService
from jumpedia.services.contexts import AnyInteractionContextT
from jumpedia.services.dtos.member import MemberData
from jumpedia.services.dtos.user import BasicUserData, UserData

lazy from jumpedia.services.internal.permission import PermissionService
lazy from jumpedia.services.member import MemberExistenceService
from jumpedia.services.user import UserExistenceService


@dataclass(frozen=True, slots=True, eq=False)
class ApiService:
    _ctx: AnyInteractionContextT

    _api_key_repository: ApiKeyRepository

    _community_access_service: CommunityAccessService
    _member_existence_service: MemberExistenceService
    _user_existence_service: UserExistenceService
    _permission_service: PermissionService

    def create_key(
        self, community_name: CommunityNameStr, user_data: BasicUserData
    ) -> tuple[MemberEntity, NakedApiKey]:
        member = self._get_member_if_permitted(community_name, user_data)

        # Replacing a key would break every program using it
        if self._api_key_repository.exists(member.member_id):
            raise MemberAlreadyHasApiKey(member)

        api_key = NakedApiKey.generate()

        self._api_key_repository.create(ApiKeyInsert(member.member_id, api_key.hash))

        return (member, api_key)

    def delete_key(
        self, community_name: CommunityNameStr, user_data: BasicUserData
    ) -> MemberEntity:
        member = self._get_member_if_permitted(community_name, user_data)

        if not self._api_key_repository.exists(member.member_id):
            raise MemberDoesNotHaveApiKey(member)

        self._api_key_repository.delete(member.member_id)

        return member

    def _get_member_if_permitted(
        self, community_name: CommunityNameStr, user_data: BasicUserData
    ) -> MemberEntity:
        self._permission_service.ensure_meta_rank(MetaRank.ADMINISTRATOR, None)

        community = self._community_access_service.get_by_name_or_raise(community_name)
        user = self._user_existence_service.get_or_create(UserData(
            user_data.user_id,
            user_data.user_name
        ))

        return self._member_existence_service.get_or_create(
            MemberData(BasicUserData(user.user_id, user.name), community.community_id)
        )
