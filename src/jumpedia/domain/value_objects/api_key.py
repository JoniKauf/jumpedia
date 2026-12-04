import hashlib
import secrets
import typing as t
from dataclasses import dataclass, field

from jumpedia.domain.typing.member import MemberID

_BYTE_COUNT: t.Final[int] = 32


@dataclass(frozen=True, slots=True)
class NakedApiKey:
    """An API key that should never be stored or shared directly.
    
    It represents an API key that either just got created or input by the user. Only
    the user should store the actual key, while the database only stores its hash."""

    key: str

    @classmethod
    def generate(cls) -> t.Self:
        return cls(secrets.token_urlsafe(_BYTE_COUNT))

    @property
    def hash(self) -> bytes:
        return hashlib.sha256(self.key.encode("utf-8")).digest()