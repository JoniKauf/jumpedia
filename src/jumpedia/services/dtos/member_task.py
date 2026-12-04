from jumpedia.domain.entities.member import MemberEntity
from jumpedia.domain.entities.member_task import MemberTaskEntity
from jumpedia.domain.entities.task import TaskEntity
from jumpedia.domain.errors.internal import dataclass
from jumpedia.domain.typing.attribute import AnyAttributeTypeT, UserAttributeTypeT
from jumpedia.domain.typing.field_mapping import (
    AbstractFieldMappingEntityToStringT,
    FrozenFieldMappingEntityToSlotTypeT,
    FrozenFieldMappingEntityToStrings,
)
from jumpedia.domain.typing.member import MemberID
from jumpedia.domain.typing.member_task import MemberTaskID


@dataclass(frozen=True, slots=True)
class MemberTaskInfo:
    task: TaskEntity
    member_task: MemberTaskEntity
    member: MemberEntity
    data: FrozenFieldMappingEntityToSlotTypeT[AnyAttributeTypeT]


@dataclass(frozen=True, slots=True)
class PreparedBulkGiveTasks:
    member_id: MemberID
    given_by_id: MemberID
    # Each task with its user field mapping, in the order of the file.
    tasks: tuple[
        tuple[TaskEntity, FrozenFieldMappingEntityToStrings[UserAttributeTypeT]], ...
    ]


@dataclass(frozen=True, slots=True)
class PreparedBulkTakeTasks:
    member_task_ids: tuple[MemberTaskID, ...]


@dataclass(frozen=True, slots=True)
class PreparedBulkEditMemberFieldMappings:
    # The whole user field mapping each edited given task ends up with.
    member_tasks: tuple[
        tuple[
            MemberTaskEntity, AbstractFieldMappingEntityToStringT[UserAttributeTypeT]
        ],
        ...,
    ]
