import typing as t
from string.templatelib import Template

import discord

from jumpedia.domain.enums.concept import Concept
from jumpedia.domain.errors.business import (
    AliasCountLimitSurpassed,
    AliasesDidNotChange,
    AliasesNotUnique,
    AnyBusinessErrorT,
    PasteApiUnreachable,
    AttributeMentionedMoreThanOnce,
    AttributeNotMentioned,
    CannotChangeOwnRank,
    CannotChangeRankOfUserWithEqualOrHigherPower,
    CannotChangeToRankOfEqualOrHigherPower,
    CollectionDidNotChange,
    CollectionEntryNotFoundViaSyn,
    CommunityLimitOutOfRange,
    CountLimitReached,
    DoubleBacktick,
    EmptyString,
    FieldMappingAttributesNotUnique,
    FileLineCountsDiffer,
    FileNotUtf8,
    FileTooBig,
    InvalidSlotForSlotType,
    MemberAlreadyHasApiKey,
    MemberAlreadyHasTask,
    MemberDoesNotHaveApiKey,
    MemberDoesNotHaveTask,
    NewCollectionUnfittingForExistingFieldSlots,
    NewNameEqualToCurrent,
    NoDefaultSelectedList,
    NoLinesInFile,
    NotAllowed,
    NotDoableForKindedAttribute,
    NotFoundByName,
    NotFoundBySyn,
    NotInCommunity,
    NotInServer,
    NotUniqueSlots,
    NotUniqueValuesAndAliasesAcrossCollection,
    ServerAlreadyConnectedToACommunity,
    ServerAlreadyLinked,
    SlotCountConfigLimitExceeded,
    SlotCountConfigNotFulfilled,
    StringAndFileSpecified,
    StrTooLong,
    SynAlreadyTaken,
    SynsNotUnique,
    TasksDoNotMatchMinOrMaxSlotCountCriteria,
    UnknownCommand,
    UserAlreadyHasRank,
)
from jumpedia.domain.value_objects.file_line import FileLine
from jumpedia.infrastructure import paste
from jumpedia.interfaces.shared.message import mentionable, messages
from jumpedia.interfaces.shared.message.formattable import FormattableForms
from jumpedia.interfaces.shared.message.formatting import F


def _file_of(option_name: str | None) -> Template:
    return (
        t"The specified file"
        if option_name is None
        else t"The file of {F.string(option_name)}"
    )


async def handle_domain_error(
    interaction: discord.Interaction,
    e: AnyBusinessErrorT,
    file_line: FileLine | None = None,
) -> None:
    match e:
        case EmptyString():
            await messages.error(
                interaction,
                t"Empty String",
                t'You entered an empty or whitespace-only string (`""`), which is not allowed!',
                file_line=file_line,
            )

        case DoubleBacktick():
            await messages.error(
                interaction,
                t"Double Backtick",
                t"You entered a string that contains a double backtick (`` ` `` `` ` ``), which is not allowed!\n"
                + t"The reason why it is disallowed is because otherwise it would be impossible to format Discord messaged correctly!",
                file_line=file_line,
            )

        case StringAndFileSpecified():
            await messages.error(
                interaction,
                t"String And File Specified",
                t"You entered a string and specified a file, which is not allowed!\n"
                + t"When specifying a file, the string has to be an underscore (`_`).",
                file_line=file_line,
            )

        case NotInServer():
            await messages.error(
                interaction,
                t"Not In A {F.format(Concept.SERVER)}",
                t"The specified command needs to be executed in a {F.format(Concept.SERVER)}!",
                file_line=file_line,
            )

        case NotInCommunity():
            await messages.error(
                interaction,
                t"Not In A {F.format(Concept.COMMUNITY)}",
                t"The specified command needs to be executed in a {F.format(Concept.COMMUNITY)}!",
                file_line=file_line,
            )

        case ServerAlreadyLinked():
            await messages.error(
                interaction,
                t"{F.format(Concept.SERVER)} Already Linked",
                t"This {F.format(Concept.SERVER)} is already linked to a community ({F.min_mention(e.community)})!",
                file_line=file_line,
            )

        case NoDefaultSelectedList():
            await messages.error(
                interaction,
                t"No Default Selected {F.format(Concept.LIST)}",
                t"You have no {F.format(Concept.LIST)} selected and the {F.full_mention(e.community)} has no default selected {F.format(Concept.LIST)}!\n"
                + t"To resolve this, either one of these needs to be set or you need to specify a {F.format(Concept.LIST)} in the command.",
                file_line=file_line,
            )

        case NotAllowed():
            await messages.error(
                interaction,
                t"Not Allowed",
                t"You have the {F.full_mention(e.rank)}, but you at least need the {F.full_mention(e.required)} to perform this action!",
                file_line=file_line,
            )

        case NotFoundByName():
            await messages.error(
                interaction,
                t"{F.format(e.concept)} Not Found",
                t"No {F.format(e.concept)} with the name {F.string(str(e.name))} could be found!",
                file_line=file_line,
            )

        case NotFoundBySyn():
            await messages.error(
                interaction,
                t"{F.format(e.concept)} Not Found",
                t"No {F.format(e.concept)} with the name or alias {F.string(str(e.syn))} could be found!",
                file_line=file_line,
            )

        # From here on AI generated by ChatGPT and fixed by me because why TF not for
        # this BS work?
        case StrTooLong():
            await messages.error(
                interaction,
                t"{F.format(e.concept)} String Too Long",
                t"The specified string {F.string(str(e.s))} exceeds the maximum allowed length of {F.string(str(e.limit))} characters!",
                file_line=file_line,
            )

        case FileTooBig():
            await messages.error(
                interaction,
                t"File Too Big",
                _file_of(e.option_name)
                + t" has a size of {F.string(str(e.size))} bytes, which exceeds the maximum allowed size of {F.string(str(e.limit))} bytes!",
                file_line=file_line,
            )

        case FileNotUtf8():
            await messages.error(
                interaction,
                t"File Not UTF-8",
                _file_of(e.option_name) + t" is not a UTF-8 encoded text file!",
                file_line=file_line,
            )

        case NewNameEqualToCurrent():
            await messages.error(
                interaction,
                t"Name Did Not Change",
                t"The specified name is already the current name of the {F.full_mention(e.entity)}!",
                file_line=file_line,
            )

        case AliasesDidNotChange():
            await messages.error(
                interaction,
                t"Aliases Did Not Change",
                t"The specified aliases are identical to the current aliases of the {F.full_mention(e.entity)}!",
                warning=True,
                file_line=file_line,
            )

        case CollectionDidNotChange():
            await messages.error(
                interaction,
                t"{F.format(Concept.COLLECTION)} Did Not Change",
                t"The specified {F.format(Concept.COLLECTION)} is identical to the current one!",
                warning=True,
                file_line=file_line,
            )

        case SlotCountConfigLimitExceeded():
            await messages.error(
                interaction,
                t"Invalid Slot Count Configuration",
                t"The specified slot count configuration is invalid!\n"
                + t"The minimum slot count must be between {F.string(str(e.min_min))} and {F.string(str(e.min_max))}.\n"
                + t"The maximum slot count must be at least the minimum slot count"
                + (
                    t" and at most {F.string(str(e.max_max))}."
                    if e.max_max is not None
                    else t"."
                ),
                file_line=file_line,
            )

        case TasksDoNotMatchMinOrMaxSlotCountCriteria():
            headers = (
                f"{FormattableForms.from_formattable(Concept.TASK).singular.title()} Name",
                f"Invalid {FormattableForms.from_formattable(Concept.FIELD).singular.title()} For {FormattableForms.from_formattable(Concept.ATTRIBUTE).singular.title()} {mentionable.get_name_of_mentionable(e.attribute)}",
            )
            rows = (
                ((str(task.name),), (str(slot) for slot in field))
                for task, field in e.invalid.items()
            )

            try:
                link = paste.create_and_get_link(headers, rows)
            except Exception:
                debug_msg = t"Paste API is currently not reachable, so a list of invalid {F.format(Concept.FIELD, plural=True)} cannot be shown!"
            else:
                debug_msg = t"All invalid {F.format(Concept.FIELD, plural=True)}:\n{F.raw(link)}"
            await messages.error(
                interaction,
                t"Invalid Existing {F.format(Concept.FIELD, plural=True)}",
                t"The new {F.format(Concept.FIELD_SLOT)} count configuration cannot be applied because some existing {F.format(Concept.FIELD, plural=True)} for the given {F.full_mention(e.attribute)} would exceed the new bounds!\n\n"
                + debug_msg,
                file_line=file_line,
            )

        case MemberDoesNotHaveTask():
            await messages.error(
                interaction,
                t"{F.format(Concept.MEMBER)} Does Not Have {F.format(Concept.TASK)}",
                t"The {F.full_mention(e.member)} does not have the specified {F.format(Concept.TASK)}!",
                file_line=file_line,
            )

        case MemberAlreadyHasTask():
            await messages.error(
                interaction,
                t"{F.format(Concept.MEMBER)} Already Has {F.format(Concept.TASK)}",
                t"The {F.full_mention(e.member)} already has the {F.full_mention(e.task)}!",
                file_line=file_line,
            )

        case CountLimitReached():
            await messages.error(
                interaction,
                t"{F.format(e.concept)} Limit Reached",
                t"The maximum number of {F.format(e.concept, plural=True)} ({F.string(str(e.limit))}) has already been reached!",
                file_line=file_line,
            )

        case AliasCountLimitSurpassed():
            await messages.error(
                interaction,
                t"Too Many Aliases",
                t"The specified aliases exceed the maximum allowed alias count of {F.string(str(e.limit))} for {F.string(str(e.entity_name))}!",
                file_line=file_line,
            )

        case ServerAlreadyConnectedToACommunity():
            await messages.error(
                interaction,
                t"{F.format(Concept.SERVER)} Already Linked",
                t"This {F.format(Concept.SERVER)} is already linked to the {F.full_mention(e.community)}!",
                file_line=file_line,
            )

        case SynAlreadyTaken():
            await messages.error(
                interaction,
                t"Name Or Alias Already Taken",
                t"The specified "
                + (t"alias" if e.alias_of_new_collides else t"name")
                + t" {F.string(str(e.new))} is already used by "
                + (t"an alias" if e.alias_of_current_collides else t"the name")
                + t" of the {F.full_mention(e.current)}!",
                file_line=file_line,
            )

        case AliasesNotUnique():
            await messages.error(
                interaction,
                t"Aliases Not Unique",
                t"The specified aliases are not unique!\n"
                + t"The alias {F.string(str(e.collision),)} was specified more than once.",
                file_line=file_line,
            )

        case SynsNotUnique():
            await messages.error(
                interaction,
                t"Names And Aliases Not Unique",
                t"The specified names and aliases are not unique!\n"
                + t"The string {F.string(str(e.collision))} was specified more than once.",
                file_line=file_line,
            )

        case NotUniqueValuesAndAliasesAcrossCollection():
            await messages.error(
                interaction,
                t"Not Unique Values And Aliases Across {F.format(Concept.COLLECTION)}",
                t"The specified values and aliases of the collection are not fully unique!\n"
                + t"The "
                + (
                    t""
                    if e.first_colliding_alias is None
                    else t"alias {F.string(str(e.first_colliding_alias))} of the "
                )
                + t"value {F.string(str(e.first_value))} collides with the "
                + (
                    t""
                    if e.second_colliding_alias is None
                    else t"alias {F.string(str(e.second_colliding_alias))} of the "
                )
                + t"value {F.string(str(e.second_value))}.",
                file_line=file_line,
            )

        case CommunityLimitOutOfRange():
            await messages.error(
                interaction,
                t"Limit Out Of Range",
                t"The community limit {F.string(str(e.name))} must be between {F.string(str(e.min))} and {F.string(str(e.max))}, but {F.string(str(e.limit))} was specified!",
                file_line=file_line,
            )

        case PasteApiUnreachable():
            await messages.error(
                interaction,
                t"API Unreachable",
                t"The API {F.string(str(e.api))} is currently unreachable!",
                file_line=file_line,
            )

        case NotDoableForKindedAttribute():
            await messages.error(
                interaction,
                t"Operation Not Supported For Kinded {F.format(Concept.ATTRIBUTE)}",
                t"This operation cannot be performed on a kinded {F.format(Concept.ATTRIBUTE)}!",
                file_line=file_line,
            )

        case AttributeMentionedMoreThanOnce():
            await messages.error(
                interaction,
                t"{F.format(Concept.ATTRIBUTE)} Specified More Than Once",
                t"The {F.full_mention(e.attribute)} was specified more than once!",
                file_line=file_line,
            )

        case AttributeNotMentioned():
            await messages.error(
                interaction,
                t"{F.format(Concept.ATTRIBUTE)} Not Specified",
                t"The {F.full_mention(e.attribute)} was not specified!",
                file_line=file_line,
            )

        case NewCollectionUnfittingForExistingFieldSlots():
            headers = (
                f"{FormattableForms.from_formattable(Concept.TASK).singular.title()} Name",
                f"Only Invalid {FormattableForms.from_formattable(Concept.FIELD_SLOT).plural.title()} For {FormattableForms.from_formattable(Concept.ATTRIBUTE).singular.title()} {mentionable.get_name_of_mentionable(e.attribute)}",
            )
            rows = (
                ((str(task.name),), (str(slot) for slot in field))
                for task, field in e.task_to_invalid_slots.items()
            )

            try:
                link = paste.create_and_get_link(headers, rows)
            except Exception:
                debug_msg = t"Paste API is currently not reachable, so a list of invalid {F.format(Concept.FIELD_SLOT, plural=True)} cannot be shown!"
            else:
                debug_msg = t"All invalid {F.format(Concept.FIELD_SLOT, plural=True)}:\n{F.raw(link)}"

            await messages.error(
                interaction,
                t"Invalid Existing {F.format(Concept.FIELD_SLOT, plural=True)}",
                t"The new {F.format(Concept.COLLECTION)} cannot be applied because some existing {F.format(Concept.TASK, plural=True)} would contain invalid field slots!\n\n"
                + debug_msg,
                file_line=file_line,
            )

        case FieldMappingAttributesNotUnique():
            await messages.error(
                interaction,
                t"{F.format(Concept.ATTRIBUTE)} Not Unique In {F.format(Concept.FIELD_MAPPING)} Defintion",
                t"The {F.full_mention(e.collision)} was specified more than once in the {F.format(Concept.FIELD_MAPPING)} definition!",
                file_line=file_line,
            )

        case SlotCountConfigNotFulfilled():
            field_config = e.attribute.field_config
            await messages.error(
                interaction,
                t"Slot Count Requirement Not Fulfilled",
                t"The {F.full_mention(e.attribute)} requires between {F.string(str(field_config.min_slot_count))} and {F.string(str(field_config.max_slot_count))} {F.format(Concept.FIELD_SLOT, plural=True)}!\n"
                + t"The specified {F.format(Concept.FIELD)} has {F.string(str(len(e.field)))} {F.format(Concept.FIELD_SLOT, plural=True)} and does therefore not fulfill this requirement.",
                file_line=file_line,
            )

        case CollectionEntryNotFoundViaSyn():
            await messages.error(
                interaction,
                t"{F.format(Concept.COLLECTION_ENTRY)} Not Found",
                t"No entry in the {F.format(Concept.COLLECTION)} of the {F.full_mention(e.attribute)} with the name or alias {F.string(str(e.syn))} could be found!",
                file_line=file_line,
            )

        case NotUniqueSlots():
            await messages.error(
                interaction,
                t"Duplicate Field Slots",
                t"The {F.full_mention(e.attribute)} does not allow duplicate field slots, but at least one was specified more than once!",
                file_line=file_line,
            )

        case CannotChangeOwnRank():
            await messages.error(
                interaction,
                t"Cannot Change Own Rank",
                t"You cannot change your own rank!",
                file_line=file_line,
            )

        case CannotChangeRankOfUserWithEqualOrHigherPower():
            await messages.error(
                interaction,
                t"Insufficient Rank",
                t"You cannot change the rank of a user with an equal or higher rank than your own!\n"
                + t"You have the {F.full_mention(e.actor_rank)}, but the target user has the {F.full_mention(e.target_rank)}.",
                file_line=file_line,
            )

        case CannotChangeToRankOfEqualOrHigherPower():
            await messages.error(
                interaction,
                t"Insufficient Rank",
                t"You cannot assign a rank that is equal to or higher than your own!\n"
                + t"You have the {F.full_mention(e.actor_rank)}, but attempted to assign the {F.full_mention(e.target_rank)}.",
                file_line=file_line,
            )

        case UserAlreadyHasRank():
            await messages.error(
                interaction,
                t"{F.format(e.user_concept)} Already Has Rank",
                t"The specified {F.format(e.user_concept)} already has this rank assigned!",
                file_line=file_line,
            )

        case InvalidSlotForSlotType():
            await messages.error(
                interaction,
                t"Invalid {F.format(Concept.FIELD_SLOT)}",
                t"The {F.format(Concept.FIELD_SLOT)} {F.string(str(e.slot))} is not valid for the {F.full_mention(e.slot_type)}!",
                file_line=file_line,
            )

        case UnknownCommand():
            await messages.error(
                interaction,
                t"Unknown Command",
                t"The command {F.string(str(e.name), short=False)} does not exist!",
                file_line=file_line,
            )

        case NoLinesInFile():
            await messages.error(
                interaction,
                t"No Lines In File",
                t"The file of {F.string(e.option_name)} does not contain any lines!",
            )

        case FileLineCountsDiffer():
            body = t"Line n of every file belongs to the same task, so every file needs the same number of lines!\n"

            for name, count in e.line_counts:
                body += t"\n- {F.string(name)}: {F.string(str(count), embedded=False)}"

            await messages.error(interaction, t"File Line Counts Differ", body)

        case MemberAlreadyHasApiKey():
            await messages.error(
                interaction,
                t"{F.format(Concept.MEMBER)} Already Has {F.format(Concept.API_KEY)}",
                t"The {F.full_mention(e.member)} already has an {F.format(Concept.API_KEY)}, which cannot be shown again!\n"
                + t"If it got lost, nuke it and create a new one.",
            )

        case MemberDoesNotHaveApiKey():
            await messages.error(
                interaction,
                t"{F.format(Concept.MEMBER)} Does Not Have {F.format(Concept.API_KEY)}",
                t"The {F.full_mention(e.member)} does not have an {F.format(Concept.API_KEY)}!",
            )

        case _:
            t.assert_never(e)
