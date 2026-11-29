import typing as t
from dataclasses import dataclass

from jumpedia.domain.entities.attribute import AttributeEntity
from jumpedia.domain.entities.community import CommunityEntity
from jumpedia.domain.entities.list import ListEntity
from jumpedia.domain.entities.member import MemberEntity
from jumpedia.domain.entities.member_task import MemberTaskEntity
from jumpedia.domain.entities.task import TaskEntity
from jumpedia.domain.enums.attribute import AttributeKind, AttributeType
from jumpedia.domain.enums.concept import Concept
from jumpedia.domain.enums.edit_mode import FieldMappingEditMode
from jumpedia.domain.errors.business import (
    MemberAlreadyHasTask,
    MemberDoesNotHaveTask,
    NotFoundBySyn,
)
from jumpedia.domain.sentinels.default import DEFAULT
from jumpedia.domain.typing.attribute import (
    AnyAttributeTypeT,
    AttributeID,
    SlotTypeT,
    TaskAttributeTypeT,
    UserAttributeTypeT,
)
from jumpedia.domain.typing.collection_entry import FrozenCollectionT
from jumpedia.domain.typing.community import CommunityID
from jumpedia.domain.typing.field_mapping import (
    FrozenFieldMappingEntityToStrings,
    RawFieldMappingT,
)
from jumpedia.domain.typing.list import ListID
from jumpedia.domain.typing.task import TaskID
from jumpedia.domain.value_objects.attribute import AttributeSynStr
from jumpedia.domain.value_objects.field_slot import FieldSlotStr
from jumpedia.domain.value_objects.filter import FilterT
from jumpedia.domain.value_objects.index import Index
from jumpedia.domain.value_objects.list import ListNameStr

lazy from jumpedia.repositories.attribute import AttributeRepository
lazy from jumpedia.repositories.collection_entry import CollectionEntryRepository
lazy from jumpedia.repositories.community import CommunityNameStr
from jumpedia.repositories.dtos.member_field_slot import MemberFieldSlotInsert
from jumpedia.repositories.dtos.member_task import MemberTaskInsert

lazy from jumpedia.repositories.member_field_slot import MemberFieldSlotRepository
lazy from jumpedia.repositories.member_task import MemberTaskRepository
lazy from jumpedia.repositories.task import TaskRepository
from jumpedia.services.dtos.bulk import BulkLine
from jumpedia.services.dtos.member_task import (
    MemberTaskInfo,
    PreparedBulkGiveTasks,
    PreparedBulkTakeTasks,
)
from jumpedia.services.dtos.user import UserRef

lazy from jumpedia.services.internal.field_mapping import (
    FieldMappingBuildService,
    FieldMappingService,
)
lazy from jumpedia.services.list import ListAccessService, ListCacheT
lazy from jumpedia.services.member import MemberAccessService
lazy from jumpedia.services.task import TaskAccessService


@dataclass(frozen=True, slots=True, eq=False)
class MemberTaskService:
    _attribute_repository: AttributeRepository
    _collection_entry_repository: CollectionEntryRepository
    _member_field_slot_repository: MemberFieldSlotRepository
    _member_task_repository: MemberTaskRepository

    _field_mapping_build_service: FieldMappingBuildService
    _member_access_service: MemberAccessService
    _task_access_service: TaskAccessService

    def give_to_user(
        self,
        syn: FieldSlotStr,
        list_name: ListNameStr | DEFAULT,
        user_field_mapping: RawFieldMappingT,
        target_user: UserRef | DEFAULT,
    ) -> tuple[MemberEntity, TaskEntity]:
        _, actor_member, lst, task = self._task_access_service.get_convenient(
            DEFAULT, list_name, syn, False
        )

        target_member = self._member_access_service.get_target_member_if_actor_member_is_permitted_to_act_for_others(
            actor_member, target_user
        )

        given_by_id = actor_member.member_id

        del actor_member, target_user

        existing_member_task = (
            self._member_task_repository.get_by_member_id_and_task_id(
                target_member.member_id, task.task_id
            )
        )

        if existing_member_task is not None:
            raise MemberAlreadyHasTask(target_member, task)

        ATTRIBUTE_TYPES: t.Final = AttributeType.USER.as_set()
        ATTRIBUTE_KINDS: t.Final = AttributeKind.NONE_KINDED

        syn_to_attr = self._attribute_repository.get_syn_to_attribute_by_list_id(
            lst.list_id, ATTRIBUTE_TYPES, ATTRIBUTE_KINDS
        )
        attr_id_to_collection = (
            self._collection_entry_repository.get_grouped_collections_by_list_id(
                lst.list_id, ATTRIBUTE_TYPES, ATTRIBUTE_KINDS
            )
        )

        ufm = self._field_mapping_build_service.build_raw(
            user_field_mapping, syn_to_attr, attr_id_to_collection
        )

        member_task = self._member_task_repository.create(
            MemberTaskInsert(
                target_member.member_id, task.list_id, task.task_id, given_by_id
            )
        )

        if ufm:
            inserts: list[MemberFieldSlotInsert] = []

            for attr, field in ufm.items():
                for i, slot in enumerate(field):
                    inserts.append(
                        MemberFieldSlotInsert(
                            member_task.member_task_id,
                            attr.attribute_id,
                            Index(i),
                            slot,
                        )
                    )

            if inserts:
                self._member_field_slot_repository.create_many(inserts)

        return target_member, task

    def take_from_user(
        self,
        task_syn: FieldSlotStr,
        list_name: ListNameStr | DEFAULT,
        target_user: UserRef | DEFAULT,
    ) -> tuple[MemberEntity, TaskEntity]:
        _, actor_member, _, task = self._task_access_service.get_convenient(
            DEFAULT, list_name, task_syn, False
        )

        target_member = self._member_access_service.get_target_member_if_actor_member_is_permitted_to_act_for_others(
            actor_member, target_user
        )

        del actor_member, target_user

        existing_target_member = (
            self._member_task_repository.get_by_member_id_and_task_id(
                target_member.member_id, task.task_id
            )
        )

        if existing_target_member is None:
            raise MemberDoesNotHaveTask(target_member)

        self._member_task_repository.delete(existing_target_member.member_task_id)

        return target_member, task

    def edit_member_field_mapping(
        self,
        new_member_field_mapping: RawFieldMappingT,
        edit_mode: FieldMappingEditMode,
        target_user: UserRef | DEFAULT,
        task_syn: FieldSlotStr,
        list_name: ListNameStr | DEFAULT,
    ) -> tuple[MemberEntity, TaskEntity]:
        _, actor_member, lst, task = self._task_access_service.get_convenient(
            DEFAULT, list_name, task_syn, False
        )

        target_member = self._member_access_service.get_target_member_if_actor_member_is_permitted_to_act_for_others(
            actor_member, target_user
        )

        del actor_member, target_user

        member_task = self._member_task_repository.get_by_member_id_and_task_id(
            target_member.member_id, task.task_id
        )

        if member_task is None:
            raise MemberDoesNotHaveTask(target_member)

        ATTRIBUTE_TYPES: t.Final = AttributeType.USER.as_set()
        ATTRIBUTE_KINDS: t.Final = AttributeKind.NONE_KINDED

        syn_to_attr = self._attribute_repository.get_syn_to_attribute_by_list_id(
            lst.list_id, ATTRIBUTE_TYPES, ATTRIBUTE_KINDS
        )
        attr_id_to_collection = (
            self._collection_entry_repository.get_grouped_collections_by_list_id(
                lst.list_id, ATTRIBUTE_TYPES, ATTRIBUTE_KINDS
            )
        )
        id_to_attr = {attr.attribute_id: attr for attr in syn_to_attr.values()}

        new_mfm = self._field_mapping_build_service.build_edit(
            edit_mode,
            {
                id_to_attr[attr_id]: field
                for attr_id, field in self._member_field_slot_repository.get_field_mapping_by_member_id_and_task_id(
                    target_member.member_id, task.task_id
                ).items()
            },
            new_member_field_mapping,
            syn_to_attr,
            attr_id_to_collection,
        )

        del new_member_field_mapping

        self._member_field_slot_repository.replace_all_by_member_task_id(
            member_task.member_task_id,
            (
                MemberFieldSlotInsert(
                    member_task.member_task_id, attr.attribute_id, Index(i), slot
                )
                for attr, field in new_mfm.items()
                for i, slot in enumerate(field)
            ),
        )

        return target_member, task

    # --- Bulk --- #
    # Writes what MemberTaskPrepareService verified, in a few batched calls.

    def bulk_give_to_user(self, prepared: PreparedBulkGiveTasks) -> None:
        member_tasks = self._member_task_repository.create_many(
            MemberTaskInsert(
                prepared.member_id, task.list_id, task.task_id, prepared.given_by_id
            )
            for task, _ in prepared.tasks
        )
        inserts: list[MemberFieldSlotInsert] = []

        for member_task, (_, ufm) in zip(member_tasks, prepared.tasks, strict=True):
            for attr, field in ufm.items():
                for i, slot in enumerate(field):
                    inserts.append(
                        MemberFieldSlotInsert(
                            member_task.member_task_id,
                            attr.attribute_id,
                            Index(i),
                            slot,
                        )
                    )

        if inserts:
            self._member_field_slot_repository.create_many(inserts)

    def bulk_take_from_user(self, prepared: PreparedBulkTakeTasks) -> None:
        self._member_task_repository.delete_many(prepared.member_task_ids)


@dataclass(frozen=True, slots=True, eq=False)
class MemberTaskPrepareService:
    _attribute_repository: AttributeRepository
    _collection_entry_repository: CollectionEntryRepository
    _member_task_repository: MemberTaskRepository
    _task_repository: TaskRepository

    _field_mapping_build_service: FieldMappingBuildService
    _list_access_service: ListAccessService
    _member_access_service: MemberAccessService

    # --- Bulk --- #
    # Every line is verified before the confirmation, so it is never asked for files
    # that would fail. Each line is verified against the result of the lines before
    # it. Every line names its own list, and each list is loaded once.
    # MemberTaskService writes the result once confirmed.

    def bulk_give_to_user(
        self,
        target_user: UserRef | DEFAULT,
        lines: t.Sequence[
            BulkLine[tuple[FieldSlotStr, RawFieldMappingT, ListNameStr | DEFAULT]]
        ],
    ) -> tuple[PreparedBulkGiveTasks, MemberEntity]:
        target_member, actor_member = self._get_target_member(target_user)

        ATTRIBUTE_TYPES: t.Final = AttributeType.USER.as_set()
        ATTRIBUTE_KINDS: t.Final = AttributeKind.NONE_KINDED

        lists: ListCacheT = {}
        # Per list: its tasks and its user attributes
        syn_to_task: dict[ListID, t.Mapping[FieldSlotStr, TaskEntity]] = {}
        syn_to_attr: dict[
            ListID, t.Mapping[AttributeSynStr, AttributeEntity[UserAttributeTypeT]]
        ] = {}
        attr_id_to_collection: dict[
            ListID, t.Mapping[AttributeID, FrozenCollectionT]
        ] = {}
        owned_task_ids: set[TaskID] = set()

        verified: list[
            tuple[TaskEntity, FrozenFieldMappingEntityToStrings[AnyAttributeTypeT]]
        ] = []

        for line in lines:
            with line.blame():
                task_syn, user_field_mapping, list_name = line.value

                _, _, lst = self._list_access_service.get_convenient_cached(
                    lists, list_name
                )

                if lst.list_id not in syn_to_task:
                    syn_to_task[lst.list_id] = (
                        self._task_repository.get_syn_to_task_by_list_id(lst.list_id)
                    )
                    syn_to_attr[lst.list_id] = (
                        self._attribute_repository.get_syn_to_attribute_by_list_id(
                            lst.list_id, ATTRIBUTE_TYPES, ATTRIBUTE_KINDS
                        )
                    )
                    attr_id_to_collection[lst.list_id] = (
                        self._collection_entry_repository.get_grouped_collections_by_list_id(
                            lst.list_id, ATTRIBUTE_TYPES, ATTRIBUTE_KINDS
                        )
                    )
                    owned_task_ids.update(
                        task.task_id
                        for task in self._member_task_repository.get_member_tasks_and_tasks_by_list_id_and_member_id(
                            lst.list_id, target_member.member_id
                        ).values()
                    )

                task = _get_by_syn_or_raise(syn_to_task[lst.list_id], task_syn)

                if task.task_id in owned_task_ids:
                    raise MemberAlreadyHasTask(target_member, task)

                owned_task_ids.add(task.task_id)

                ufm = self._field_mapping_build_service.build_raw(
                    user_field_mapping,
                    syn_to_attr[lst.list_id],
                    attr_id_to_collection[lst.list_id],
                )

                verified.append((task, ufm))

        return (
            PreparedBulkGiveTasks(
                target_member.member_id, actor_member.member_id, tuple(verified)
            ),
            target_member,
        )

    def bulk_take_from_user(
        self,
        target_user: UserRef | DEFAULT,
        lines: t.Sequence[BulkLine[tuple[FieldSlotStr, ListNameStr | DEFAULT]]],
    ) -> tuple[PreparedBulkTakeTasks, MemberEntity]:
        target_member, _ = self._get_target_member(target_user)

        lists: ListCacheT = {}
        # Per list: its tasks
        syn_to_task: dict[ListID, t.Mapping[FieldSlotStr, TaskEntity]] = {}
        task_id_to_member_task: dict[TaskID, MemberTaskEntity] = {}

        to_delete: list[MemberTaskEntity] = []

        for line in lines:
            with line.blame():
                task_syn, list_name = line.value

                _, _, lst = self._list_access_service.get_convenient_cached(
                    lists, list_name
                )

                if lst.list_id not in syn_to_task:
                    syn_to_task[lst.list_id] = (
                        self._task_repository.get_syn_to_task_by_list_id(lst.list_id)
                    )
                    task_id_to_member_task.update(
                        (task.task_id, member_task)
                        for member_task, task in self._member_task_repository.get_member_tasks_and_tasks_by_list_id_and_member_id(
                            lst.list_id, target_member.member_id
                        ).items()
                    )

                task = _get_by_syn_or_raise(syn_to_task[lst.list_id], task_syn)

                # Popped, so a task on a later line counts as already taken
                member_task = task_id_to_member_task.pop(task.task_id, None)

                if member_task is None:
                    raise MemberDoesNotHaveTask(target_member)

                to_delete.append(member_task)

        return (
            PreparedBulkTakeTasks(
                tuple(member_task.member_task_id for member_task in to_delete)
            ),
            target_member,
        )

    def _get_target_member(
        self, target_user: UserRef | DEFAULT
    ) -> tuple[MemberEntity, MemberEntity]:
        """The member the files are for, and the member using the command."""

        _, actor_member = self._member_access_service.get_convenient(DEFAULT)

        return (
            self._member_access_service.get_target_member_if_actor_member_is_permitted_to_act_for_others(
                actor_member, target_user
            ),
            actor_member,
        )


@dataclass(frozen=True, slots=True, eq=False)
class MemberTaskQueryService:
    _field_mapping_service: FieldMappingService

    def get_info(
        self,
        syn: FieldSlotStr,
        target_user: UserRef | DEFAULT,
        list_name: ListNameStr | DEFAULT,
    ) -> MemberTaskInfo:
        return self._field_mapping_service.get_info(syn, list_name, target_user)

    def get_summaries(
        self,
        filter: FilterT | None,
        sort: t.Sequence[tuple[AttributeSynStr, bool]],
        yield_: t.Sequence[AttributeSynStr],
        target_user: UserRef | DEFAULT,
        list_name: ListNameStr | DEFAULT,
    ) -> frozendict[
        AttributeEntity[AnyAttributeTypeT],
        tuple[tuple[SlotTypeT, ...], ...],
    ]:
        return self._field_mapping_service.get_summaries(
            filter, sort, yield_, list_name, target_user, False
        )

    def get_summaries_missing(
        self,
        filter: FilterT | None,
        sort: t.Sequence[tuple[AttributeSynStr, bool]],
        yield_: t.Sequence[AttributeSynStr],
        target_user: UserRef | DEFAULT,
        list_name: ListNameStr | DEFAULT,
    ) -> frozendict[
        AttributeEntity[TaskAttributeTypeT],
        tuple[tuple[SlotTypeT, ...], ...],
    ]:
        return self._field_mapping_service.get_summaries(
            filter, sort, yield_, list_name, target_user, True
        )


@dataclass(frozen=True, slots=True, eq=False)
class MemberTaskAccessService:
    _member_task_repository: MemberTaskRepository

    _member_access_service: MemberAccessService
    _task_access_service: TaskAccessService

    def get_member_task_or_raise(
        self, target_user: UserRef | DEFAULT, community_id: CommunityID, task_id: TaskID
    ) -> tuple[MemberEntity, MemberTaskEntity]:
        target_member = self._member_access_service.get_or_create_with_user_ref(
            target_user, community_id
        )
        member_task = self._member_task_repository.get_by_member_id_and_task_id(
            target_member.member_id, task_id
        )

        if member_task is None:
            raise MemberDoesNotHaveTask(target_member)

        return target_member, member_task

    def get_convenient(
        self,
        community_name: CommunityNameStr | DEFAULT,
        list_name: ListNameStr | DEFAULT,
        task_syn: FieldSlotStr,
        task_only_by_name: bool,
        target_user: UserRef | DEFAULT,
    ) -> tuple[
        CommunityEntity,
        MemberEntity,
        ListEntity,
        TaskEntity,
        MemberEntity,
        MemberTaskEntity,
    ]:
        community, member, lst, task = self._task_access_service.get_convenient(
            community_name, list_name, task_syn, task_only_by_name
        )

        return (community, member, lst, task) + (
            self.get_member_task_or_raise(
                target_user, community.community_id, task.task_id
            )
        )


def _get_by_syn_or_raise(
    syn_to_task: t.Mapping[FieldSlotStr, TaskEntity], syn: FieldSlotStr
) -> TaskEntity:
    task = syn_to_task.get(syn)

    if task is None:
        raise NotFoundBySyn(Concept.TASK, syn)

    return task
