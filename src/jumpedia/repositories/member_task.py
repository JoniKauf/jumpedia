import typing as t

from sqlalchemy import delete, select

from jumpedia.db.models import MemberModel, MemberTaskModel, TaskModel, UserModel
from jumpedia.domain.entities.member import MemberEntity
from jumpedia.domain.entities.member_task import MemberTaskEntity
from jumpedia.domain.entities.task import TaskEntity
from jumpedia.domain.errors.internal import NotFoundById
from jumpedia.domain.typing.list import ListID
from jumpedia.domain.typing.member import MemberID
from jumpedia.domain.typing.member_task import MemberTaskID
from jumpedia.domain.typing.task import TaskID
from jumpedia.domain.value_objects.datetime import DateTimeWrapper
from jumpedia.repositories.base import BaseRepository
from jumpedia.repositories.dtos.member_task import MemberTaskInsert
from jumpedia.repositories.member import member_model_to_entity
from jumpedia.repositories.task import task_model_to_entity
from jumpedia.repositories.user import user_model_to_entity


def member_task_model_to_entity(model: MemberTaskModel) -> MemberTaskEntity:
    return MemberTaskEntity(
        key=(model.member_task_id,),
        member_id=model.member_id,
        list_id=model.list_id,
        task_id=model.task_id,
        given_at=DateTimeWrapper(model.given_at),
        given_by=model.given_by,
    )


class MemberTaskRepository(BaseRepository):
    def create(self, member_task: MemberTaskInsert) -> MemberTaskEntity:
        obj = MemberTaskModel(
            member_id=member_task.member_id,
            list_id=member_task.list_id,
            task_id=member_task.task_id,
            given_by=member_task.given_by,
        )

        self._session.add(obj)
        self._session.flush()

        return member_task_model_to_entity(obj)

    def create_many(
        self, member_tasks: t.Iterable[MemberTaskInsert]
    ) -> tuple[MemberTaskEntity, ...]:
        """Preserves order."""
        objs = tuple(
            MemberTaskModel(
                member_id=member_task.member_id,
                list_id=member_task.list_id,
                task_id=member_task.task_id,
                given_by=member_task.given_by,
            )
            for member_task in member_tasks
        )

        self._session.add_all(objs)
        self._session.flush()

        return tuple(member_task_model_to_entity(obj) for obj in objs)

    def get_by_member_id_and_task_id(
        self, member_id: MemberID, task_id: TaskID
    ) -> MemberTaskEntity | None:
        stmt = select(MemberTaskModel).where(
            MemberTaskModel.member_id == member_id, MemberTaskModel.task_id == task_id
        )

        obj = self._session.scalar(stmt)

        return None if obj is None else member_task_model_to_entity(obj)

    def get_by_id(self, member_task_id: int) -> MemberTaskModel | None:
        return self._session.get(MemberTaskModel, member_task_id)

    def delete(self, member_task_id: MemberTaskID) -> None:
        obj = self._session.get(MemberTaskModel, member_task_id)

        if obj is None:
            raise NotFoundById(MemberTaskEntity, member_task_id)

        self._session.delete(obj)
        self._session.flush()

    def delete_many(self, member_task_ids: t.Collection[MemberTaskID]) -> None:
        self._session.execute(
            delete(MemberTaskModel).where(
                MemberTaskModel.member_task_id.in_(member_task_ids)
            )
        )

    def get_member_tasks_and_tasks_by_list_id_and_member_id(
        self,
        list_id: ListID,
        member_id: MemberID,
    ) -> frozendict[MemberTaskEntity, TaskEntity]:
        return self.get_member_tasks_and_tasks_by_list_ids_and_member_id(
            (list_id,), member_id
        )

    def get_member_tasks_and_tasks_by_list_ids_and_member_id(
        self,
        list_ids: t.Collection[ListID],
        member_id: MemberID,
    ) -> frozendict[MemberTaskEntity, TaskEntity]:
        stmt = (
            select(MemberTaskModel, TaskModel)
            .join(TaskModel, MemberTaskModel.task_id == TaskModel.task_id)
            .where(
                MemberTaskModel.member_id == member_id,
                MemberTaskModel.list_id.in_(list_ids),
            )
        )

        return frozendict(
            (member_task_model_to_entity(member_task), task_model_to_entity(task))
            for member_task, task in self._session.execute(stmt).tuples()
        )

    def get_given_by_member_by_list_id_and_member_id(
        self,
        list_id: ListID,
        member_id: MemberID,
    ) -> frozendict[MemberTaskID, MemberEntity]:
        stmt = (
            select(MemberTaskModel, MemberModel, UserModel)
            .join(MemberModel, MemberTaskModel.given_by == MemberModel.member_id)
            .join(UserModel, MemberModel.user_id == UserModel.user_id)
            .where(
                MemberTaskModel.member_id == member_id,
                MemberTaskModel.list_id == list_id,
            )
        )

        return frozendict(
            (
                member_task.member_task_id,
                member_model_to_entity(member, user_model_to_entity(user)),
            )
            for member_task, member, user in self._session.execute(stmt).tuples()
        )
