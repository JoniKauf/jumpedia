import typing as t
from dataclasses import dataclass

from jumpedia.domain.entities.task import TaskEntity
from jumpedia.domain.typing.attribute import TaskAttributeTypeT
from jumpedia.domain.typing.field_mapping import (
    AbstractFieldMappingEntityToStringT,
    FrozenFieldMappingEntityToSlotTypeT,
    FrozenFieldMappingEntityToStrings,
)
from jumpedia.domain.typing.list import ListID
from jumpedia.domain.typing.task import TaskID
from jumpedia.domain.value_objects.field_slot import FieldSlotStr


@dataclass(frozen=True, slots=True)
class PreparedDeleteTask:
    task_id: TaskID


@dataclass(frozen=True, slots=True)
class PreparedBulkCreateTasks:
    # List, name, aliases and field mapping of each task, in the order of the files.
    tasks: tuple[
        tuple[
            ListID,
            FieldSlotStr,
            tuple[FieldSlotStr, ...],
            FrozenFieldMappingEntityToStrings[TaskAttributeTypeT],
        ],
        ...,
    ]


@dataclass(frozen=True, slots=True)
class PreparedBulkEditTaskNames:
    task_id_to_new_name: t.Mapping[TaskID, FieldSlotStr]


@dataclass(frozen=True, slots=True)
class PreparedBulkEditTaskAliases:
    # All aliases each edited task ends up with.
    tasks: tuple[tuple[TaskEntity, tuple[FieldSlotStr, ...]], ...]


@dataclass(frozen=True, slots=True)
class PreparedBulkEditTaskFieldMappings:
    # The whole field mapping each edited task ends up with.
    tasks: tuple[
        tuple[TaskEntity, AbstractFieldMappingEntityToStringT[TaskAttributeTypeT]],
        ...,
    ]


@dataclass(frozen=True, slots=True)
class TaskInfo:
    task: TaskEntity
    data: FrozenFieldMappingEntityToSlotTypeT[TaskAttributeTypeT]
