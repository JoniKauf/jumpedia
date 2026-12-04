

from dataclasses import dataclass

from jumpedia.domain.entities.base import BaseEntity
from jumpedia.domain.typing.member import MemberID


@dataclass(frozen=True, slots=True)
class ApiKeyEntity(BaseEntity[MemberID]):
    key_hash: bytes

    @property
    def member_id(self) -> MemberID:
        return self.key[0]