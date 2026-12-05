import types as ts
import typing as t

from sqlalchemy import func, select

from jumpedia.db.models import MemberModel, UserModel
from jumpedia.domain.entities.member import MemberEntity
from jumpedia.domain.entities.user import UserEntity
from jumpedia.domain.enums.attribute import AttributeKind
from jumpedia.domain.enums.rank import CommunityRank
from jumpedia.domain.errors import business
from jumpedia.domain.errors.internal import NotFoundById
from jumpedia.domain.typing.community import CommunityID
from jumpedia.domain.typing.list import ListID
from jumpedia.domain.typing.member import MemberID
from jumpedia.domain.typing.user import UserID
from jumpedia.repositories import user
from jumpedia.repositories.base import BaseRepository
from jumpedia.repositories.dtos.member import MemberInsert


def member_model_to_entity(model: MemberModel) -> MemberEntity:
    return MemberEntity(
        key=(model.member_id,),
        user_id=model.user_id,
        community_id=model.community_id,
        community_rank=CommunityRank(model.community_rank),
        selected_list_id=model.selected_list_id,
    )


class MemberRepository(BaseRepository):
    def get_by_member_id(self, member_id: MemberID) -> MemberEntity | None:
        stmt = (
            select(MemberModel)
            .join(UserModel, MemberModel.user_id == UserModel.user_id)
            .where(MemberModel.member_id == member_id)
        )

        obj = self._session.scalar(stmt)

        if obj is None:
            return None

        return member_model_to_entity(obj)

    def get_by_member_id_or_raise(self, member_id: MemberID) -> MemberEntity:
        obj = self.get_by_member_id(member_id)

        if obj is None:
            raise NotFoundById(MemberEntity, member_id)

        return obj

    def get_by_user_id_and_community_id(
        self, user_id: UserID, community_id: CommunityID
    ) -> MemberEntity | None:
        stmt = select(MemberModel).where(
            MemberModel.user_id == user_id,
            MemberModel.community_id == community_id,
        )
        obj = self._session.scalar(stmt)
        return None if obj is None else member_model_to_entity(obj)

    def create(self, member: MemberInsert) -> MemberEntity:
        obj = MemberModel(
            user_id=member.user_id,
            community_id=member.community_id,
            community_rank=member.community_rank,
            selected_list_id=member.selected_list_id,
        )

        self._session.add(obj)
        self._session.flush()

        return member_model_to_entity(obj)

    def update_community_rank(
        self,
        member_id: MemberID,
        community_rank: CommunityRank,
    ) -> MemberEntity:
        obj = self._session.get(MemberModel, member_id)

        if obj is None:
            raise NotFoundById(MemberEntity, member_id)

        obj.community_rank = community_rank.value
        self._session.flush()

        return member_model_to_entity(obj)

    def update_selected_list(
        self,
        member_id: MemberID,
        selected_list_id: ListID | None,
    ) -> MemberEntity:
        obj = self._session.get(MemberModel, member_id)

        if obj is None:
            raise NotFoundById(MemberEntity, member_id)

        obj.selected_list_id = selected_list_id
        self._session.flush()

        return member_model_to_entity(obj)

    # This should only be used if everything is changed!!
    def update(
        self,
        member: MemberEntity,
    ) -> MemberEntity:
        obj = self._session.get(MemberModel, member.member_id)

        if obj is None:
            raise NotFoundById(MemberEntity, member.member_id)

        obj.community_rank = member.community_rank.value
        obj.selected_list_id = member.selected_list_id

        return member_model_to_entity(obj)

    def count_grouped_by_community_id(self) -> frozendict[CommunityID, int]:
        stmt = select(MemberModel.community_id, func.count()).group_by(
            MemberModel.community_id
        )

        return frozendict(
            {community_id: count for community_id, count in self._session.execute(stmt)}
        )

    def get_all_by_community_id(self, community_id: int) -> tuple[MemberEntity, ...]:
        stmt = (
            select(MemberModel)
            .join(UserModel, UserModel.user_id == MemberModel.user_id)
            .where(MemberModel.community_id == community_id)
        )

        return tuple(
            member_model_to_entity(
                member,
            )
            for member in self._session.scalars(stmt)
        )

    def count_by_community_id(self, community_id: int) -> int:
        stmt = (
            select(func.count())
            .select_from(MemberModel)
            .where(MemberModel.community_id == community_id)
        )
        return self._session.scalar(stmt) or 0
