"""Expected business errors that should be handled gracefully."""

import typing as t
from dataclasses import dataclass

from jumpedia.domain.entities.api_key import ApiKeyEntity
from jumpedia.domain.entities.attribute import AttributeEntity

lazy from jumpedia.domain.entities.member import MemberEntity
lazy from jumpedia.domain.entities.task import TaskEntity
from jumpedia.domain.enums.attribute import AttributeSlotType
from jumpedia.domain.enums.concept import Concept

lazy from jumpedia.domain.enums.rank import (
    AnyRankT,
    CommunityRank,
    MetaRank,
    ServerRank,
)
lazy from jumpedia.domain.typing.collection_entry import (
    AbstractCollectionT,
    FrozenCollectionT,
)
from jumpedia.domain.typing.entity import NamedEntityT

from jumpedia.domain.value_objects.api_key import NakedApiKey
lazy from jumpedia.domain.value_objects.field_slot import FieldSlotStr
lazy from jumpedia.domain.entities.community import CommunityEntity
lazy from jumpedia.domain.value_objects.string import Str

type AnyBusinessErrorT = (
    EmptyString
    | DoubleBacktick
    | StringAndFileSpecified
    | NotInServer
    | NotInCommunity
    | ServerAlreadyLinked
    | NoDefaultSelectedList
    | NotAllowed
    | NotFoundByName
    | NotFoundBySyn
    | StrTooLong
    | FileTooBig
    | FileNotUtf8
    | NewNameEqualToCurrent
    | AliasesDidNotChange
    | CollectionDidNotChange
    | SlotCountConfigLimitExceeded
    | TasksDoNotMatchMinOrMaxSlotCountCriteria
    | MemberDoesNotHaveTask
    | MemberAlreadyHasTask
    | CountLimitReached
    | AliasCountLimitSurpassed
    | ServerAlreadyConnectedToACommunity
    | SynAlreadyTaken
    | AliasesNotUnique
    | SynsNotUnique
    | NotUniqueValuesAndAliasesAcrossCollection
    | CommunityLimitOutOfRange
    | PasteApiUnreachable
    | NotDoableForKindedAttribute
    | AttributeMentionedMoreThanOnce
    | AttributeNotMentioned
    | NewCollectionUnfittingForExistingFieldSlots
    | FieldMappingAttributesNotUnique
    | SlotCountConfigNotFulfilled
    | CollectionEntryNotFoundViaSyn
    | NotUniqueSlots
    | CannotChangeOwnRank
    | CannotChangeRankOfUserWithEqualOrHigherPower
    | CannotChangeToRankOfEqualOrHigherPower
    | UserAlreadyHasRank
    | InvalidSlotForSlotType
    | UnknownCommand
    | NoLinesInFile
    | FileLineCountsDiffer
    | MemberAlreadyHasApiKey
    | MemberDoesNotHaveApiKey
    | InvalidApiKey
    | ListMustBeSpecified
)


# --- Base --- #
@dataclass()
class BusinessError(Exception):
    pass


# --- Invalid String --- #
@dataclass()
class EmptyString(BusinessError):
    pass


@dataclass()
class DoubleBacktick(BusinessError):
    pass


@dataclass()
class StringAndFileSpecified(BusinessError):
    pass


# --- Access --- #
@dataclass()
class NotInServer(BusinessError):
    pass


@dataclass()
class NotInCommunity(BusinessError):
    pass


@dataclass()
class ServerAlreadyLinked(BusinessError):
    community: CommunityEntity


@dataclass()
class NoDefaultSelectedList(BusinessError):
    community: CommunityEntity


# --- Permission --- #
@dataclass()
class NotAllowed[T: (MetaRank, CommunityRank, ServerRank)](BusinessError):
    rank: T
    required: T


# --- Not Found --- #
@dataclass()
class NotFoundByName(BusinessError):
    concept: Concept
    name: Str


@dataclass()
class NotFoundBySyn(BusinessError):
    concept: Concept
    syn: Str


# --- Invalid Input --- #
@dataclass()
class StrTooLong(BusinessError):
    concept: Concept
    s: Str
    limit: int


@dataclass()
class FileTooBig(BusinessError):
    size: int
    limit: int
    # The option of the file, if the command takes more than one file.
    option_name: str | None = None


@dataclass()
class FileNotUtf8(BusinessError):
    # The option of the file, if the command takes more than one file.
    option_name: str | None = None


# --- No Difference --- #
@dataclass()
class NewNameEqualToCurrent(BusinessError):
    entity: NamedEntityT


@dataclass()
class AliasesDidNotChange(BusinessError):
    entity: NamedEntityT
    aliases: tuple[Str, ...]


@dataclass()
class CollectionDidNotChange(BusinessError):
    collection: AbstractCollectionT


# --- Slot Count Configuration --- #
@dataclass()
class SlotCountConfigLimitExceeded(BusinessError):
    min: int
    max: int
    min_min: int
    min_max: int
    max_max: int | None


# --- Task --- #
@dataclass()
class TasksDoNotMatchMinOrMaxSlotCountCriteria(BusinessError):
    attribute: AttributeEntity
    invalid: t.Mapping[TaskEntity, tuple[FieldSlotStr, ...]]


# --- Member Task --- #
@dataclass()
class MemberDoesNotHaveTask(BusinessError):
    member: MemberEntity


@dataclass()
class MemberAlreadyHasTask(BusinessError):
    member: MemberEntity
    task: TaskEntity


# --- Count Limit Reached --- #
@dataclass()
class CountLimitReached(BusinessError):
    concept: Concept
    limit: int


@dataclass()
class AliasCountLimitSurpassed(BusinessError):
    limit: int
    entity_name: Str
    aliases: t.Sequence[Str]


# --- Server --- #
@dataclass()
class ServerAlreadyConnectedToACommunity(BusinessError):
    server_id: int
    community: CommunityEntity


# --- Misc --- #
@dataclass()
class SynAlreadyTaken(BusinessError):
    current: NamedEntityT
    new: Str
    alias_of_current_collides: bool
    alias_of_new_collides: bool


@dataclass()
class AliasesNotUnique(BusinessError):
    concept: Concept
    collision: Str


@dataclass()
class SynsNotUnique(BusinessError):
    concept: Concept
    collision: Str


@dataclass()
class NotUniqueValuesAndAliasesAcrossCollection(BusinessError):
    first_value: FieldSlotStr
    second_value: FieldSlotStr
    first_colliding_alias: FieldSlotStr | None
    second_colliding_alias: FieldSlotStr | None


@dataclass()
class CommunityLimitOutOfRange(BusinessError):
    name: Str
    limit: int
    min: int
    max: int


@dataclass()
class PasteApiUnreachable(BusinessError):
    api: Str


@dataclass()
class NotDoableForKindedAttribute(BusinessError):
    attribute: AttributeEntity


@dataclass()
class AttributeMentionedMoreThanOnce(BusinessError):
    attribute: AttributeEntity


@dataclass()
class AttributeNotMentioned(BusinessError):
    attribute: AttributeEntity


@dataclass()
class NewCollectionUnfittingForExistingFieldSlots(BusinessError):
    attribute: AttributeEntity
    new_collection: FrozenCollectionT
    task_to_invalid_slots: frozendict[TaskEntity, tuple[FieldSlotStr, ...]]


@dataclass()
class FieldMappingAttributesNotUnique(BusinessError):
    collision: AttributeEntity


@dataclass()
class SlotCountConfigNotFulfilled(BusinessError):
    attribute: AttributeEntity
    field: tuple[FieldSlotStr, ...]


@dataclass()
class CollectionEntryNotFoundViaSyn(BusinessError):
    attribute: AttributeEntity
    collection: FrozenCollectionT
    syn: FieldSlotStr


@dataclass()
class NotUniqueSlots(BusinessError):
    attribute: AttributeEntity
    field: tuple[FieldSlotStr, ...]


@dataclass()
class CannotChangeOwnRank(BusinessError):
    pass


@dataclass()
class CannotChangeRankOfUserWithEqualOrHigherPower(BusinessError):
    actor_rank: AnyRankT
    target_rank: AnyRankT


@dataclass()
class CannotChangeToRankOfEqualOrHigherPower(BusinessError):
    actor_rank: AnyRankT
    target_rank: AnyRankT


@dataclass()
class UserAlreadyHasRank(BusinessError):
    user_concept: t.Literal[Concept.USER, Concept.MEMBER]


@dataclass()
class InvalidSlotForSlotType(BusinessError):
    slot_type: AttributeSlotType
    slot: FieldSlotStr


@dataclass()
class UnknownCommand(BusinessError):
    name: Str


# --- Bulk --- #
@dataclass()
class NoLinesInFile(BusinessError):
    option_name: str


@dataclass()
class FileLineCountsDiffer(BusinessError):
    # Option name and line count of each file
    line_counts: tuple[tuple[str, int], ...]


@dataclass()
class FileLineError(BusinessError):
    """Error of a line of a file, wrapped so the line can be shown with it."""

    original: Exception
    line_index: int
    line_text: Str
    # The file the line is from. None if the error is about the line of every file.
    option_name: str | None = None


# --- Api --- #
@dataclass()
class MemberAlreadyHasApiKey(BusinessError):
    member: MemberEntity


@dataclass()
class MemberDoesNotHaveApiKey(BusinessError):
    member: MemberEntity


@dataclass()
class InvalidApiKey(BusinessError):
    # API key should NOT be shown!
    # We only need the information that it is wrong, not what it looks like.
    pass


@dataclass()
class ListMustBeSpecified(BusinessError):
    pass
