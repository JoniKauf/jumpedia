from dataclasses import dataclass

from jumpedia.domain.entities.member import MemberEntity
from jumpedia.domain.enums.rank import MetaRank
from jumpedia.domain.errors.business import (
    MemberAlreadyHasApiKey,
    MemberDoesNotHaveApiKey,
)
from jumpedia.domain.value_objects.api_key import NakedApiKey
from jumpedia.domain.value_objects.community import CommunityNameStr

lazy from jumpedia.repositories.api_key import ApiKeyRepository
from jumpedia.repositories.dtos.api_key import ApiKeyInsert

lazy from jumpedia.services.community import CommunityAccessService
from jumpedia.services.dtos.user import BasicUserData

lazy from jumpedia.services.internal.permission import PermissionService
lazy from jumpedia.services.member import MemberAccessService


@dataclass(frozen=True, slots=True, eq=False)
class ApiService:
    _api_key_repository: ApiKeyRepository

    _community_access_service: CommunityAccessService
    _member_access_service: MemberAccessService
    _permission_service: PermissionService

    def create_key(
        self, community_name: CommunityNameStr, user: BasicUserData
    ) -> tuple[MemberEntity, NakedApiKey]:
        member = self._get_member_if_permitted(community_name, user)

        # Replacing a key would break every program using it
        if self._api_key_repository.exists(member.member_id):
            raise MemberAlreadyHasApiKey(member)

        api_key = NakedApiKey.generate()

        self._api_key_repository.create(ApiKeyInsert(member.member_id, api_key.hash))

        return (member, api_key)

    def delete_key(
        self, community_name: CommunityNameStr, user: BasicUserData
    ) -> MemberEntity:
        member = self._get_member_if_permitted(community_name, user)

        if not self._api_key_repository.exists(member.member_id):
            raise MemberDoesNotHaveApiKey(member)

        self._api_key_repository.delete(member.member_id)

        return member

    def _get_member_if_permitted(
        self, community_name: CommunityNameStr, user: BasicUserData
    ) -> MemberEntity:
        self._permission_service.ensure_meta_rank(MetaRank.ADMINISTRATOR, None)

        community = self._community_access_service.get_by_name_or_raise(community_name)

        return self._member_access_service.get_or_create_with_user_ref(
            user, community.community_id
        )
