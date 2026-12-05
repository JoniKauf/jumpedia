from dataclasses import dataclass

from jumpedia.domain.typing.member import MemberID


@dataclass(frozen=True, slots=True)
class ApiKeyInsert:
    member_id: MemberID
    key_hash: bytes
