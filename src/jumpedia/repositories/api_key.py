from sqlalchemy import delete

from jumpedia.db.models import ApiKeyModel
from jumpedia.domain.entities.api_key import ApiKeyEntity
from jumpedia.domain.typing.member import MemberID
from jumpedia.repositories.base import BaseRepository
from jumpedia.repositories.dtos.api_key import ApiKeyInsert


class ApiKeyRepository(BaseRepository):
    def exists(self, member_id: MemberID) -> bool:
        return self._session.get(ApiKeyModel, member_id) is not None

    def get_by_hash(self, key_hash: bytes) -> ApiKeyEntity | None:
        obj = self._session.get(ApiKeyModel, key_hash)

        return None if obj is None else ApiKeyEntity((obj.member_id,), obj.key_hash)
    
    def create(self, api_key: ApiKeyInsert) -> None:
        self._session.add(
            ApiKeyModel(member_id=api_key.member_id, key_hash=api_key.key_hash)
        )
        self._session.flush()

    def delete(self, member_id: MemberID) -> None:
        stmt = delete(ApiKeyModel).where(ApiKeyModel.member_id == member_id)
        self._session.execute(stmt)
        self._session.flush()