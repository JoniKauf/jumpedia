import typing as t
from dataclasses import dataclass, replace

from jumpedia.domain.entities.attribute import AttributeEntity
from jumpedia.domain.entities.community import CommunityEntity
from jumpedia.domain.entities.list import ListEntity
from jumpedia.domain.entities.member import MemberEntity
from jumpedia.domain.entities.task import TaskEntity
from jumpedia.domain.enums.attribute import AttributeKind, AttributeType
from jumpedia.domain.enums.concept import Concept
from jumpedia.domain.enums.edit_mode import AliasEditMode, FieldMappingEditMode
from jumpedia.domain.enums.rank import CommunityRank
from jumpedia.domain.errors.business import (
    AliasCountLimitSurpassed,
    AliasesDidNotChange,
    CountLimitReached,
    NewNameEqualToCurrent,
    NotFoundByName,
    NotFoundBySyn,
    SynAlreadyTaken,
    SynsNotUnique,
)
from jumpedia.domain.sentinels.default import CTX_DEFAULT
from jumpedia.domain.typing.attribute import (
    SlotTypeT,
    TaskAttributeTypeT,
)
from jumpedia.domain.typing.field_mapping import (
    AbstractFieldMappingEntityToStringT,
    FrozenFieldMappingEntityToStrings,
    RawFieldMappingT,
)
from jumpedia.domain.typing.list import ListID
from jumpedia.domain.typing.task import TaskID
from jumpedia.domain.value_objects.attribute import AttributeSynStr
from jumpedia.domain.value_objects.community import CommunityNameStr
from jumpedia.domain.value_objects.field_slot import FieldSlotStr
from jumpedia.domain.value_objects.filter import FilterT
from jumpedia.domain.value_objects.index import Index
from jumpedia.domain.value_objects.list import ListNameStr

lazy from jumpedia.repositories.attribute import AttributeRepository
lazy from jumpedia.repositories.collection_entry import CollectionEntryRepository
from jumpedia.repositories.dtos.field_slot import FieldSlotInsert
from jumpedia.repositories.dtos.task import TaskAliasInsert, TaskInsert

lazy from jumpedia.repositories.field_slot import FieldSlotRepository
lazy from jumpedia.repositories.task import TaskRepository
from jumpedia.services.dtos.bulk import BulkLine
from jumpedia.services.dtos.task import (
    PreparedBulkCreateTasks,
    PreparedBulkEditTaskAliases,
    PreparedBulkEditTaskFieldMappings,
    PreparedBulkEditTaskNames,
    PreparedDeleteTask,
    TaskInfo,
)
from jumpedia.services.internal.bulk import blame

lazy from jumpedia.services.internal.edit_mode import EditModeService
lazy from jumpedia.services.internal.field_mapping import (
    FieldMappingBuildService,
    FieldMappingService,
)
lazy from jumpedia.services.internal.permission import PermissionService
lazy from jumpedia.services.internal.strs import StrsService
lazy from jumpedia.services.list import ListAccessService


@dataclass(frozen=True, slots=True, eq=False)
class TaskService:
    _attribute_repository: AttributeRepository
    _collection_entry_repository: CollectionEntryRepository
    _field_slot_repository: FieldSlotRepository
    _task_repository: TaskRepository

    _edit_mode_service: EditModeService
    _field_mapping_build_service: FieldMappingBuildService
    _list_access_service: ListAccessService
    _permission_service: PermissionService
    _strs_service: StrsService
    _task_access_service: TaskAccessService

    def create(
        self,
        task_name: FieldSlotStr,
        list_name: ListNameStr,
        aliases: t.Sequence[FieldSlotStr],
        field_mapping: RawFieldMappingT,
    ) -> TaskEntity:
        # --- Get Data --- #
        community, lst = self._list_access_service.get_convenient(
            CTX_DEFAULT, list_name
        )

        # --- Verify Rank --- #
        self._permission_service.ensure_community_rank(CommunityRank.HELPER)

        # --- Verify Limits And Syn Uniqueness --- #
        self._task_access_service.verify_new_task(
            community,
            self._task_repository.count_by_list(lst.list_id),
            task_name,
            aliases,
            self._task_repository.get_first_by_list_id_and_any_syn(
                lst.list_id, (task_name, *aliases), None
            ),
        )

        # --- Validate And Create Task Attribute Value Mapping --- #

        ATTRIBUTE_TYPES: t.Final = AttributeType.TASK.as_set()
        ATTRIBUTE_KINDS: t.Final = AttributeKind.NONE_KINDED

        syn_to_attr = self._attribute_repository.get_syn_to_attribute_by_list_id(
            lst.list_id, ATTRIBUTE_TYPES, ATTRIBUTE_KINDS
        )
        attr_id_to_collection = (
            self._collection_entry_repository.get_grouped_collections_by_list_id(
                lst.list_id, ATTRIBUTE_TYPES, ATTRIBUTE_KINDS
            )
        )

        fm = self._field_mapping_build_service.build_raw(
            field_mapping, syn_to_attr, attr_id_to_collection
        )

        del field_mapping

        # --- Create Task ---
        task_entity = self._task_repository.create(TaskInsert(lst.list_id, task_name))

        # --- Create Task Aliases ---
        self._task_repository.create_many_aliases(
            TaskAliasInsert(task_entity.task_id, Index(i), lst.list_id, alias)
            for i, alias in enumerate(aliases)
        )

        # --- Create Task Attribute Slots ---
        if fm:
            inserts: list[FieldSlotInsert] = []

            for attr, field in fm.items():
                for i, slot in enumerate(field):
                    inserts.append(
                        FieldSlotInsert(
                            task_entity.list_id,
                            task_entity.task_id,
                            attr.attribute_id,
                            Index(i),
                            slot,
                        )
                    )

            if inserts:
                _ = self._field_slot_repository.create_many(inserts)

        return task_entity

    def delete(self, prepared: PreparedDeleteTask) -> None:
        self._task_repository.delete(prepared.task_id)

    def edit_name(
        self, task_name: FieldSlotStr, new_name: FieldSlotStr, list_name: ListNameStr
    ) -> FieldSlotStr:
        _, lst, task = self._task_access_service.get_convenient(
            CTX_DEFAULT, list_name, task_name, True
        )

        self._permission_service.ensure_community_rank(CommunityRank.MODERATOR)

        self._task_access_service.verify_new_name(
            task,
            new_name,
            self._task_repository.get_by_list_id_and_syn(lst.list_id, new_name),
        )

        self._task_repository.update_name(task.task_id, new_name)

        return task.name

    def edit_aliases(
        self,
        new_aliases: tuple[FieldSlotStr, ...],
        edit_mode: AliasEditMode,
        task_name: FieldSlotStr,
        list_name: ListNameStr,
    ) -> TaskEntity:
        community, lst, task = self._task_access_service.get_convenient(
            CTX_DEFAULT, list_name, task_name, True
        )

        self._permission_service.ensure_community_rank(CommunityRank.MODERATOR)

        current_aliases = self._task_repository.get_aliases_by_task_id(task.task_id)
        new_aliases = self._task_access_service.get_new_aliases(
            edit_mode, current_aliases, new_aliases
        )

        self._task_access_service.verify_new_aliases(
            community,
            task,
            current_aliases,
            new_aliases,
            self._task_repository.get_first_by_list_id_and_any_syn(
                lst.list_id, new_aliases, task.task_id
            ),
        )

        self._task_repository.update_aliases(
            task.task_id,
            (
                TaskAliasInsert(task.task_id, Index(i), lst.list_id, alias)
                for i, alias in enumerate(new_aliases)
            ),
        )

        return task

    def edit_field_mapping(
        self,
        new_field_mapping: RawFieldMappingT,
        edit_mode: FieldMappingEditMode,
        task_name: FieldSlotStr,
        list_name: ListNameStr,
    ) -> TaskEntity:
        _, lst, task = self._task_access_service.get_convenient(
            CTX_DEFAULT, list_name, task_name, True
        )

        self._permission_service.ensure_community_rank(CommunityRank.MODERATOR)

        ATTRIBUTE_TYPES: t.Final = AttributeType.TASK.as_set()
        ATTRIBUTE_KINDS: t.Final = AttributeKind.NONE_KINDED

        syn_to_attr = self._attribute_repository.get_syn_to_attribute_by_list_id(
            lst.list_id, ATTRIBUTE_TYPES, ATTRIBUTE_KINDS
        )

        attr_id_to_collection = (
            self._collection_entry_repository.get_grouped_collections_by_list_id(
                lst.list_id, ATTRIBUTE_TYPES, ATTRIBUTE_KINDS
            )
        )
        new_fm = self._field_mapping_build_service.build_edit(
            edit_mode,
            self._field_mapping_build_service.by_attribute(
                self._field_slot_repository.get_field_mapping_by_task_id(task.task_id),
                syn_to_attr,
            ),
            new_field_mapping,
            syn_to_attr,
            attr_id_to_collection,
        )

        self._field_slot_repository.replace_all_by_task_id(
            task.task_id,
            (
                FieldSlotInsert(
                    task.list_id, task.task_id, attr.attribute_id, Index(i), slot
                )
                for attr, field in new_fm.items()
                for i, slot in enumerate(field)
            ),
        )

        return task

    # --- Bulk --- #
    # Writes what TaskPrepareService verified, in a few batched calls.

    def bulk_create(self, prepared: PreparedBulkCreateTasks) -> tuple[TaskEntity, ...]:
        tasks = self._task_repository.create_many(
            TaskInsert(list_id, task_name)
            for list_id, task_name, _, _ in prepared.tasks
        )
        alias_inserts: list[TaskAliasInsert] = []
        slot_inserts: list[FieldSlotInsert] = []

        for task_entity, (_, _, aliases, fm) in zip(tasks, prepared.tasks, strict=True):
            for i, alias in enumerate(aliases):
                alias_inserts.append(
                    TaskAliasInsert(
                        task_entity.task_id, Index(i), task_entity.list_id, alias
                    )
                )

            for attr, field in fm.items():
                for i, slot in enumerate(field):
                    slot_inserts.append(
                        FieldSlotInsert(
                            task_entity.list_id,
                            task_entity.task_id,
                            attr.attribute_id,
                            Index(i),
                            slot,
                        )
                    )

        if alias_inserts:
            self._task_repository.create_many_aliases(alias_inserts)

        if slot_inserts:
            self._field_slot_repository.create_many(slot_inserts)

        return tasks

    def bulk_edit_name(self, prepared: PreparedBulkEditTaskNames) -> None:
        self._task_repository.update_names(prepared.task_id_to_new_name)

    def bulk_edit_aliases(self, prepared: PreparedBulkEditTaskAliases) -> None:
        # All old aliases are removed before the new ones are added, so an alias may
        # move from one task to another within the same file.
        self._task_repository.update_many_aliases(
            tuple(task.task_id for task, _ in prepared.tasks),
            (
                TaskAliasInsert(task.task_id, Index(i), task.list_id, alias)
                for task, aliases in prepared.tasks
                for i, alias in enumerate(aliases)
            ),
        )

    def bulk_edit_field_mapping(
        self, prepared: PreparedBulkEditTaskFieldMappings
    ) -> None:
        self._field_slot_repository.replace_all_by_task_ids(
            tuple(task.task_id for task, _ in prepared.tasks),
            (
                FieldSlotInsert(
                    task.list_id, task.task_id, attr.attribute_id, Index(i), slot
                )
                for task, fm in prepared.tasks
                for attr, field in fm.items()
                for i, slot in enumerate(field)
            ),
        )


@dataclass(frozen=True, slots=True, eq=False)
class TaskPrepareService:
    _attribute_repository: AttributeRepository
    _collection_entry_repository: CollectionEntryRepository
    _field_slot_repository: FieldSlotRepository
    _task_repository: TaskRepository

    _field_mapping_build_service: FieldMappingBuildService
    _list_access_service: ListAccessService
    _permission_service: PermissionService
    _strs_service: StrsService
    _task_access_service: TaskAccessService

    def delete(
        self, task_name: FieldSlotStr, list_name: ListNameStr
    ) -> tuple[PreparedDeleteTask, ListEntity, TaskEntity]:
        _, lst, task = self._task_access_service.get_convenient(
            CTX_DEFAULT, list_name, task_name, True
        )

        self._permission_service.ensure_community_rank(CommunityRank.MODERATOR)

        return PreparedDeleteTask(task.task_id), lst, task

    # --- Bulk --- #
    # Every line is verified before the confirmation, so it is never asked for files
    # that would fail. Each line is verified against the result of the lines before
    # it. All lists named in the files are loaded at once, before the first line.
    # TaskService writes the result once confirmed.

    def bulk_create(
        self,
        lines: t.Sequence[
            BulkLine[
                FieldSlotStr,
                ListNameStr,
                tuple[FieldSlotStr, ...],
                RawFieldMappingT,
            ]
        ],
    ) -> PreparedBulkCreateTasks:
        ATTRIBUTE_TYPES: t.Final = AttributeType.TASK.as_set()
        ATTRIBUTE_KINDS: t.Final = AttributeKind.NONE_KINDED

        # --- Get Data --- #
        community, lists, list_ids = self._get_lists(
            {line.value[1] for line in lines}, CommunityRank.HELPER
        )

        syn_to_task = self._task_repository.get_syn_to_task_by_list_ids(list_ids)
        task_count = self._task_repository.count_by_lists(list_ids)
        syn_to_attr = self._attribute_repository.get_syn_to_attribute_by_list_ids(
            list_ids, ATTRIBUTE_TYPES, ATTRIBUTE_KINDS
        )
        attr_id_to_collection = (
            self._collection_entry_repository.get_grouped_collections_by_list_ids(
                list_ids, ATTRIBUTE_TYPES, ATTRIBUTE_KINDS
            )
        )

        # Per list: the names and aliases of the tasks of earlier lines
        new_syns: dict[ListID, set[FieldSlotStr]] = {}

        verified: list[
            tuple[
                ListID,
                FieldSlotStr,
                tuple[FieldSlotStr, ...],
                FrozenFieldMappingEntityToStrings[TaskAttributeTypeT],
            ]
        ] = []

        # --- Verify Every Line --- #
        for line in lines:
            with blame(line):
                task_name, list_name, aliases, field_mapping = line.value

                lst = self._list_access_service.get_named_or_raise(lists, list_name)
                list_new_syns = new_syns.setdefault(lst.list_id, set())

                self._task_access_service.verify_new_task(
                    community,
                    task_count.get(lst.list_id, 0),
                    task_name,
                    aliases,
                    self._task_access_service.get_loaded_first_by_any_syn(
                        syn_to_task.get(lst.list_id, {}), (task_name, *aliases), None
                    ),
                )

                for syn in (task_name, *aliases):
                    # Taken by a task of an earlier line
                    if syn in list_new_syns:
                        raise SynsNotUnique(Concept.TASK, syn)

                list_new_syns.update((task_name, *aliases))

                fm = self._field_mapping_build_service.build_raw(
                    field_mapping,
                    syn_to_attr.get(lst.list_id, frozendict()),
                    attr_id_to_collection,
                )

                task_count[lst.list_id] = task_count.get(lst.list_id, 0) + 1
                verified.append((lst.list_id, task_name, aliases, fm))

        return PreparedBulkCreateTasks(tuple(verified))

    def bulk_edit_name(
        self,
        lines: t.Sequence[BulkLine[FieldSlotStr, FieldSlotStr, ListNameStr]],
    ) -> PreparedBulkEditTaskNames:
        # --- Get Data --- #
        _, lists, list_ids = self._get_lists(
            {line.value[2] for line in lines}, CommunityRank.MODERATOR
        )

        # Per list: its tasks as before the files
        syn_to_task = self._task_repository.get_syn_to_task_by_list_ids(list_ids)
        # Per list: its tasks as after the lines so far
        syn_to_task_id, id_to_task = _split_syn_to_task(syn_to_task, list_ids)

        task_id_to_new_name: dict[TaskID, FieldSlotStr] = {}

        # --- Verify Every Line --- #
        for line in lines:
            with blame(line):
                task_name, new_name, list_name = line.value

                lst = self._list_access_service.get_named_or_raise(lists, list_name)
                list_syn_to_task = syn_to_task.get(lst.list_id, {})
                list_syn_to_task_id = syn_to_task_id[lst.list_id]
                list_id_to_task = id_to_task[lst.list_id]

                task = self._task_access_service.get_loaded_by_name_or_raise(
                    list_syn_to_task_id, list_id_to_task, task_name
                )

                existing_task_id = list_syn_to_task_id.get(new_name)

                self._task_access_service.verify_new_name(
                    task,
                    new_name,
                    (
                        None
                        if existing_task_id is None
                        # The task that had the name before the files, if it had one.
                        else (
                            list_syn_to_task.get(new_name)
                            or list_id_to_task[existing_task_id],
                            new_name,
                        )
                    ),
                )

                # The old name stays taken, as all names are written at once and the
                # database could otherwise see the same name twice in between.
                list_syn_to_task_id[new_name] = task.task_id
                list_id_to_task[task.task_id] = replace(task, name=new_name)

                task_id_to_new_name[task.task_id] = new_name

        return PreparedBulkEditTaskNames(task_id_to_new_name)

    def bulk_edit_aliases(
        self,
        edit_mode: AliasEditMode,
        lines: t.Sequence[
            BulkLine[FieldSlotStr, tuple[FieldSlotStr, ...], ListNameStr]
        ],
    ) -> PreparedBulkEditTaskAliases:
        # --- Get Data --- #
        community, lists, list_ids = self._get_lists(
            {line.value[2] for line in lines}, CommunityRank.MODERATOR
        )

        # Per list: its tasks, as after the lines so far
        syn_to_task = self._task_repository.get_syn_to_task_by_list_ids(list_ids)
        id_to_aliases: dict[TaskID, tuple[FieldSlotStr, ...]] = dict(
            self._task_repository.get_grouped_aliases_by_list_ids(list_ids)
        )
        # Per list: its tasks by name, which this does not change
        syn_to_task_id, id_to_task = _split_syn_to_task(syn_to_task, list_ids)

        edited: dict[TaskID, TaskEntity] = {}

        # --- Verify Every Line --- #
        for line in lines:
            with blame(line):
                task_name, new_aliases, list_name = line.value

                lst = self._list_access_service.get_named_or_raise(lists, list_name)
                list_syn_to_task = syn_to_task.setdefault(lst.list_id, {})

                task = self._task_access_service.get_loaded_by_name_or_raise(
                    syn_to_task_id[lst.list_id], id_to_task[lst.list_id], task_name
                )

                current_aliases = id_to_aliases.get(task.task_id, ())
                new_aliases = self._task_access_service.get_new_aliases(
                    edit_mode, current_aliases, new_aliases
                )

                self._task_access_service.verify_new_aliases(
                    community,
                    task,
                    current_aliases,
                    new_aliases,
                    self._task_access_service.get_loaded_first_by_any_syn(
                        list_syn_to_task, new_aliases, task.task_id
                    ),
                )

                for alias in current_aliases:
                    del list_syn_to_task[alias]

                for alias in new_aliases:
                    list_syn_to_task[alias] = task

                id_to_aliases[task.task_id] = new_aliases
                edited[task.task_id] = task

        return PreparedBulkEditTaskAliases(
            tuple((task, id_to_aliases[task_id]) for task_id, task in edited.items())
        )

    def bulk_edit_field_mapping(
        self,
        edit_mode: FieldMappingEditMode,
        lines: t.Sequence[BulkLine[FieldSlotStr, ListNameStr, RawFieldMappingT]],
    ) -> PreparedBulkEditTaskFieldMappings:
        ATTRIBUTE_TYPES: t.Final = AttributeType.TASK.as_set()
        ATTRIBUTE_KINDS: t.Final = AttributeKind.NONE_KINDED

        # --- Get Data --- #
        _, lists, list_ids = self._get_lists(
            {line.value[1] for line in lines}, CommunityRank.MODERATOR
        )

        syn_to_task = self._task_repository.get_syn_to_task_by_list_ids(list_ids)
        syn_to_attr = self._attribute_repository.get_syn_to_attribute_by_list_ids(
            list_ids, ATTRIBUTE_TYPES, ATTRIBUTE_KINDS
        )
        attr_id_to_collection = (
            self._collection_entry_repository.get_grouped_collections_by_list_ids(
                list_ids, ATTRIBUTE_TYPES, ATTRIBUTE_KINDS
            )
        )
        saved_fm = self._field_slot_repository.get_task_field_mapping_by_list_ids(
            list_ids
        )

        # Per list: its tasks by name
        syn_to_task_id, id_to_task = _split_syn_to_task(syn_to_task, list_ids)

        # A task on more than one line gets the edits of all its lines.
        task_id_to_fm: dict[
            TaskID, AbstractFieldMappingEntityToStringT[TaskAttributeTypeT]
        ] = {}

        edited: dict[TaskID, TaskEntity] = {}

        # --- Verify Every Line --- #
        for line in lines:
            with blame(line):
                task_name, list_name, new_field_mapping = line.value

                lst = self._list_access_service.get_named_or_raise(lists, list_name)
                list_syn_to_attr = syn_to_attr.get(lst.list_id, frozendict())

                task = self._task_access_service.get_loaded_by_name_or_raise(
                    syn_to_task_id[lst.list_id], id_to_task[lst.list_id], task_name
                )

                current_fm = (
                    task_id_to_fm[task.task_id]
                    if task.task_id in task_id_to_fm
                    else self._field_mapping_build_service.by_attribute(
                        saved_fm.get(task.task_id, frozendict()), list_syn_to_attr
                    )
                )

                task_id_to_fm[task.task_id] = (
                    self._field_mapping_build_service.build_edit(
                        edit_mode,
                        current_fm,
                        new_field_mapping,
                        list_syn_to_attr,
                        attr_id_to_collection,
                    )
                )
                edited[task.task_id] = task

        return PreparedBulkEditTaskFieldMappings(
            tuple((task, task_id_to_fm[task_id]) for task_id, task in edited.items())
        )

    def _get_lists(
        self, list_names: t.Collection[ListNameStr], rank: CommunityRank
    ) -> tuple[
        CommunityEntity, dict[ListNameStr | CTX_DEFAULT, ListEntity], set[ListID]
    ]:
        """Every list named in the files, after checking the rank the command needs."""

        community, lists = self._list_access_service.get_convenient_many(
            list_names
        )

        self._permission_service.ensure_community_rank(rank)

        return (community, lists, {lst.list_id for lst in lists.values()})


@dataclass(frozen=True, slots=True, eq=False)
class TaskQueryService[ListDefaultT: (CTX_DEFAULT, t.Never) = t.Never]:
    _field_mapping_service: FieldMappingService[ListDefaultT]

    def get_info(
        self, syn: FieldSlotStr, list_name: ListNameStr | ListDefaultT
    ) -> TaskInfo:
        return self._field_mapping_service.get_info(syn, list_name)

    def get_summaries(
        self,
        filter: FilterT | None,
        sort: t.Sequence[tuple[AttributeSynStr, bool]],
        yield_: t.Sequence[AttributeSynStr],
        list_name: ListNameStr | CTX_DEFAULT,
    ) -> frozendict[
        AttributeEntity[TaskAttributeTypeT],
        tuple[tuple[SlotTypeT, ...], ...],
    ]:
        return self._field_mapping_service.get_summaries(
            filter, sort, yield_, list_name
        )


@dataclass(frozen=True, slots=True, eq=False)
class TaskAccessService[ListDefaultT: (CTX_DEFAULT, t.Never) = t.Never]:
    _task_repository: TaskRepository

    _edit_mode_service: EditModeService
    _list_access_service: ListAccessService[ListDefaultT]
    _strs_service: StrsService

    def get_by_list_and_name_or_raise(
        self, lst: ListEntity, name: FieldSlotStr
    ) -> TaskEntity:
        task = self._task_repository.get_by_list_id_and_name(lst.list_id, name)

        if task is None:
            raise NotFoundByName(Concept.TASK, name)

        return task

    def get_by_list_and_syn_or_raise(
        self, lst: ListEntity, syn: FieldSlotStr
    ) -> TaskEntity:
        tup = self._task_repository.get_by_list_id_and_syn(lst.list_id, syn)

        if tup is None:
            raise NotFoundBySyn(Concept.TASK, syn)

        return tup[0]

    # --- Loaded --- #
    # For bulk files, where every task of the lists is loaded once.

    def get_loaded_by_name_or_raise(
        self,
        syn_to_task_id: t.Mapping[FieldSlotStr, TaskID],
        id_to_task: t.Mapping[TaskID, TaskEntity],
        name: FieldSlotStr,
    ) -> TaskEntity:
        task_id = syn_to_task_id.get(name)

        # Only the name, not the aliases, like `get_by_list_and_name_or_raise`
        if task_id is None or id_to_task[task_id].name != name:
            raise NotFoundByName(Concept.TASK, name)

        return id_to_task[task_id]

    def get_loaded_by_syn_or_raise(
        self, syn_to_task: t.Mapping[FieldSlotStr, TaskEntity], syn: FieldSlotStr
    ) -> TaskEntity:
        task = syn_to_task.get(syn)

        if task is None:
            raise NotFoundBySyn(Concept.TASK, syn)

        return task

    def get_loaded_first_by_any_syn(
        self,
        syn_to_task: t.Mapping[FieldSlotStr, TaskEntity],
        syns: t.Iterable[FieldSlotStr],
        exclude_task_id: TaskID | None,
    ) -> tuple[TaskEntity, FieldSlotStr] | None:
        """Like `TaskRepository.get_first_by_list_id_and_any_syn`."""

        for syn in syns:
            task = syn_to_task.get(syn)

            if task is not None and task.task_id != exclude_task_id:
                return (task, syn)

        return None

    # --- Verify --- #
    # Every check shared by a single command and its bulk command.

    def verify_new_task(
        self,
        community: CommunityEntity,
        task_count: int,
        task_name: FieldSlotStr,
        aliases: t.Sequence[FieldSlotStr],
        existing_same_syn: tuple[TaskEntity, FieldSlotStr] | None,
    ) -> None:
        # --- Verify Limit Of Count Not Exceeded --- #
        if task_count >= community.limits.list_task_count_max:
            raise CountLimitReached(Concept.TASK, community.limits.list_task_count_max)

        syns: tuple[FieldSlotStr, ...] = (task_name, *aliases)

        if len(aliases) > community.limits.field_slot_count_max:
            raise AliasCountLimitSurpassed(
                community.limits.field_slot_count_max, task_name, tuple(aliases)
            )

        # --- Verify Syn Uniquness Across Each Other And Across All Tasks --- #
        self._strs_service.validate_unique_syns(syns, Concept.TASK)

        if existing_same_syn is not None:
            colliding_task, colliding_syn = existing_same_syn

            raise SynAlreadyTaken(
                *existing_same_syn,
                colliding_task.name != colliding_syn,
                colliding_syn != task_name,
            )

    def verify_new_name(
        self,
        task: TaskEntity,
        new_name: FieldSlotStr,
        existing_task_and_syn: tuple[TaskEntity, FieldSlotStr] | None,
    ) -> None:
        # Exactly equal (real matches, not just norm)
        if task.name.real == new_name.real:
            raise NewNameEqualToCurrent(task)

        if existing_task_and_syn is not None:
            existing_task, existing_syn = existing_task_and_syn

            # False if the current task has the same name but with different casing
            if not (
                existing_task.task_id == task.task_id and task.name == existing_syn
            ):
                raise SynAlreadyTaken(
                    existing_task, new_name, existing_task.name != existing_syn, False
                )

    def get_new_aliases(
        self,
        edit_mode: AliasEditMode,
        current_aliases: tuple[FieldSlotStr, ...],
        new_aliases: tuple[FieldSlotStr, ...],
    ) -> tuple[FieldSlotStr, ...]:
        """All aliases a task ends up with after the edit."""

        self._strs_service.validate_unique_aliases(new_aliases, Concept.TASK)

        return self._edit_mode_service.handle_alias_edit(
            edit_mode, current_aliases, new_aliases, Concept.TASK
        )

    def verify_new_aliases(
        self,
        community: CommunityEntity,
        task: TaskEntity,
        current_aliases: tuple[FieldSlotStr, ...],
        new_aliases: tuple[FieldSlotStr, ...],
        existing_task_and_syn: tuple[TaskEntity, FieldSlotStr] | None,
    ) -> None:
        """`existing_task_and_syn` is the first other task with one of the aliases."""

        # If aliases exactly equal to existing ones (including order even tho technically unimportant)
        if FieldSlotStr.sequence_real_equals(current_aliases, new_aliases):
            raise AliasesDidNotChange(task, new_aliases)

        if len(new_aliases) > community.limits.field_slot_count_max:
            raise AliasCountLimitSurpassed(
                community.limits.field_slot_count_max, task.name, new_aliases
            )

        # Check if name collision with current task
        for alias in new_aliases:
            if alias == task.name:
                raise SynAlreadyTaken(task, alias, False, True)

        # Check syn collision for other tasks (collisions with aliases of current task are allowed)
        if existing_task_and_syn is not None:
            existing_task, existing_syn = existing_task_and_syn

            raise SynAlreadyTaken(
                existing_task, existing_syn, existing_task.name != existing_syn, True
            )

    def get_convenient(
        self,
        community_name: CommunityNameStr | CTX_DEFAULT,
        list_name: ListNameStr | ListDefaultT,
        task_syn: FieldSlotStr,
        task_only_by_name: bool,
    ) -> tuple[CommunityEntity, ListEntity, TaskEntity]:
        community, lst = self._list_access_service.get_convenient(
            community_name, list_name
        )
        task = (
            self.get_by_list_and_name_or_raise(lst, task_syn)
            if task_only_by_name
            else self.get_by_list_and_syn_or_raise(lst, task_syn)
        )

        return (community, lst, task)


def _split_syn_to_task(
    syn_to_task: t.Mapping[ListID, t.Mapping[FieldSlotStr, TaskEntity]],
    list_ids: t.Collection[ListID],
) -> tuple[
    dict[ListID, dict[FieldSlotStr, TaskID]], dict[ListID, dict[TaskID, TaskEntity]]
]:
    """Split per list, so a renamed task only has to be replaced once."""

    syn_to_task_id: dict[ListID, dict[FieldSlotStr, TaskID]] = {}
    id_to_task: dict[ListID, dict[TaskID, TaskEntity]] = {}

    for list_id in list_ids:
        syn_to_task_id[list_id] = {}
        id_to_task[list_id] = {}

        for syn, task in syn_to_task.get(list_id, {}).items():
            syn_to_task_id[list_id][syn] = task.task_id
            id_to_task[list_id][task.task_id] = task

    return syn_to_task_id, id_to_task
