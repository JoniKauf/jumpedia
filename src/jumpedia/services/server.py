from dataclasses import dataclass

from jumpedia.domain.entities.community import CommunityEntity
from jumpedia.domain.enums.rank import ServerRank
from jumpedia.domain.errors.business import ServerAlreadyLinked
from jumpedia.domain.value_objects.community import CommunityNameStr

lazy from jumpedia.repositories.community import CommunityRepository
lazy from jumpedia.repositories.server import ServerRepository
lazy from jumpedia.services.community import CommunityAccessService
lazy from jumpedia.services.contexts import DiscordInteractionContext
lazy from jumpedia.services.internal.permission import PermissionService, ServerPermissionService


@dataclass(frozen=True, slots=True, eq=False)
class ServerService:
    _ctx: DiscordInteractionContext

    _community_repository: CommunityRepository
    _server_repository: ServerRepository

    _community_access_service: CommunityAccessService
    _server_permission_service: ServerPermissionService

    def link(self, community_name: CommunityNameStr) -> CommunityEntity:
        self._server_permission_service.ensure_server_rank(
            required_server_rank=ServerRank.ADMINISTRATOR
        )

        community = self._community_repository.get_by_server_id(self._ctx._server_id)

        if community is not None:
            raise ServerAlreadyLinked(community)

        community = self._community_access_service.get_by_name_or_raise(community_name)

        self._server_repository.link(community, self._ctx._server_id)

        return community

    def unlink(self) -> CommunityEntity:
        self._server_permission_service.ensure_server_rank(
            required_server_rank=ServerRank.ADMINISTRATOR
        )

        community = self._ctx.community()

        self._server_repository.unlink(self._ctx._server_id)

        return community
