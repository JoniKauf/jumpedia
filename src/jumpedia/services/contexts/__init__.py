from dataclasses import dataclass

from jumpedia.domain.entities.user import UserEntity
from jumpedia.domain.enums.rank import ServerRank
from jumpedia.domain.typing.community import CommunityID
from jumpedia.domain.typing.member import MemberID
from jumpedia.domain.typing.server import ServerID
from jumpedia.domain.typing.user import UserID

# Information for Discord commands
@dataclass(frozen=True, slots=True)
class ServerInteractionContext:
    # For every Discord interaction we want to save the user. This has the side effect
    # that we always have the user object.
    user: UserEntity
    server_id: ServerID
    server_rank: ServerRank

# Information for the API
@dataclass(frozen=True, slots=True)
class MemberInteractionContext:
    member_id: MemberID


type AnyInteractionContextT = ServerInteractionContext | MemberInteractionContext

