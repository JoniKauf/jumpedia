from dataclasses import dataclass

from jumpedia.domain.entities.list import ListEntity
from jumpedia.domain.entities.member import MemberEntity
from jumpedia.domain.entities.user import UserEntity
from jumpedia.domain.enums.rank import CommunityRank, ServerRank
from jumpedia.domain.sentinels.unknown import UNKNOWN
from jumpedia.domain.typing.community import CommunityID
from jumpedia.domain.typing.list import ListID
from jumpedia.domain.typing.user import UserID
from jumpedia.domain.value_objects.user import UserNameStr
from jumpedia.services.dtos.user import BasicUserData


@dataclass(frozen=True, slots=True)
class BasicMemberData:
    user: BasicUserData
    community_id: CommunityID


@dataclass(frozen=True, slots=True)
class MemberData(BasicMemberData):
    community_rank: CommunityRank = CommunityRank.DEFAULT
    selected_list_id: ListID | None = None


@dataclass(frozen=True, slots=True)
class UserAndMemberInfo:
    user: UserEntity
    server_rank: ServerRank | UNKNOWN
    member_info: MemberInfo | None


@dataclass(frozen=True, slots=True)
class MemberInfo:
    member: MemberEntity
    selected_list: ListEntity | None


@dataclass(frozen=True, slots=True)
class CommunityRankEdited:
    before: MemberEntity
    after: MemberEntity


@dataclass(frozen=True, slots=True)
class SelectedListEdited:
    before: MemberEntity
    after: MemberEntity
    list_after: ListEntity | None
