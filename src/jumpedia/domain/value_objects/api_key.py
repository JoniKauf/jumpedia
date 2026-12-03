import hashlib
import secrets
import typing as t
from dataclasses import dataclass, field

_BYTE_COUNT: t.Final[int] = 32


@dataclass(frozen=True, slots=True)
class ApiKey:
    value: str = field(repr=False)

    @classmethod
    def generate(cls) -> t.Self:
        return cls(secrets.token_urlsafe(_BYTE_COUNT))

    @property
    def hash(self) -> bytes:
        return hashlib.sha256(self.value.encode("utf-8")).digest()
