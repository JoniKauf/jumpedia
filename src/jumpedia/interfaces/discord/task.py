import typing as t
from string.templatelib import Template

import discord
from discord import app_commands

from jumpedia.domain.enums.concept import Concept
from jumpedia.domain.enums.edit_mode import AliasEditMode, FieldMappingEditMode
from jumpedia.domain.sentinels.default import CTX_DEFAULT
from jumpedia.domain.value_objects.field_slot import FieldSlotStr
from jumpedia.domain.value_objects.list import ListNameStr
from jumpedia.infrastructure.utils import expr
from jumpedia.interfaces.discord import ctx
from jumpedia.interfaces.discord.base import BaseDiscordInterface
from jumpedia.interfaces.shared import bindings
from jumpedia.interfaces.shared.bindings import user_ref
from jumpedia.interfaces.shared.command import groups
from jumpedia.interfaces.shared.enums.edit_mode import (
    AliasEditModeInterfaceEnum,
    FieldMappingEditModeInterfaceEnum,
)
from jumpedia.interfaces.shared.message import formatting, messages
from jumpedia.interfaces.shared.message.formatting import F


class TaskDiscordInterface(
    BaseDiscordInterface,
    command_group_name=groups.concept_to_command_group_name(Concept.TASK, plural=False),
):
    edit_group = groups.create_edit_group()
    bulk_group = groups.create_bulk_group()

    @app_commands.command()
    @ctx.with_context()
    async def info(
        self,
        ctx: ctx.CommandContext,
        task_name_or_alias: str,
        list_name: str | None = None,
    ) -> None:
        info = ctx.services.task_query.get_info(
            FieldSlotStr(task_name_or_alias),
            CTX_DEFAULT if list_name is None else ListNameStr(list_name),
        )

        await messages.object_info(
            ctx.interaction,
            info.task,
            {
                str(attr.name): tuple(map(formatting.typed_slot_to_str, field))
                for attr, field in info.data.items()
            },
        )

    @app_commands.command()
    @ctx.with_context()
    async def create(
        self,
        ctx: ctx.CommandContext,
        task_name: str,
        list_name: str,
        aliases_dsl_sequence: str,
        field_mapping_dsl: str,
    ) -> None:
        task = ctx.services.task.create(
            FieldSlotStr(task_name),
            ListNameStr(list_name),
            bindings.sequence.task_aliases(aliases_dsl_sequence),
            bindings.mapping.field_mapping(field_mapping_dsl),
        )

        await messages.object_created(ctx.interaction, task)

    @app_commands.command()
    @ctx.with_context()
    async def nuke(
        self, ctx: ctx.CommandContext, task_name: str, list_name: str
    ) -> None:
        prepared, lst, task = ctx.services.task_prepare.delete(
            FieldSlotStr(task_name), ListNameStr(list_name)
        )

        await messages.nuke_object_on_confirmation(
            ctx.interaction,
            to_nuke=task,
            parent=lst,
            consequences=t"All its associated field and user field data will be deleted!",
            execute=lambda: ctx.services.task.delete(prepared),
        )

    @edit_group.command(name="name")
    @ctx.with_context()
    async def edit_name(
        self,
        ctx: ctx.CommandContext,
        task_name: str,
        new_task_name: str,
        list_name: str,
    ) -> None:
        after = FieldSlotStr(new_task_name)
        before = ctx.services.task.edit_name(
            FieldSlotStr(task_name), after, ListNameStr(list_name)
        )

        await messages.object_name_edited(ctx.interaction, Concept.TASK, before, after)

    @edit_group.command(name="aliases")
    @ctx.with_context()
    async def edit_aliases(
        self,
        ctx: ctx.CommandContext,
        task_name: str,
        new_task_aliases_dsl_sequence: str,
        list_name: str,
        edit_mode: AliasEditModeInterfaceEnum,
    ) -> None:
        after = bindings.sequence.task_aliases(new_task_aliases_dsl_sequence)
        task = ctx.services.task.edit_aliases(
            after,
            AliasEditMode(edit_mode.value),
            FieldSlotStr(task_name),
            ListNameStr(list_name),
        )

        await messages.object_aliases_edited(ctx.interaction, task)

    @edit_group.command(name="field_mapping")
    @ctx.with_context()
    async def edit_field_mapping(
        self,
        ctx: ctx.CommandContext,
        task_name: str,
        list_name: str,
        new_field_mapping_dsl: str,
        edit_mode: FieldMappingEditModeInterfaceEnum,
    ) -> None:
        task = ctx.services.task.edit_field_mapping(
            bindings.mapping.field_mapping(new_field_mapping_dsl),
            FieldMappingEditMode(edit_mode.value),
            FieldSlotStr(task_name),
            CTX_DEFAULT if list_name is None else ListNameStr(list_name),
        )

        await messages.success(
            ctx.interaction,
            t"{F.format(Concept.TASK)} {F.format(Concept.FIELD_MAPPING)} Edited",
            t"The field mapping of the {F.full_mention(task)} was successfully edited!",
        )

    # --- Member Task --- #

    @app_commands.command()
    @ctx.with_context()
    async def info_user(
        self,
        ctx: ctx.CommandContext,
        task_name_or_alias: str,
        user: discord.User | None = None,
        list_name: str | None = None,
    ) -> None:
        info = ctx.services.member_task_query.get_info(
            FieldSlotStr(task_name_or_alias),
            user_ref.user_data(user),
            CTX_DEFAULT if list_name is None else ListNameStr(list_name),
        )

        await messages.object_info(
            ctx.interaction,
            info.task,
            {
                str(attr.name): tuple(map(formatting.typed_slot_to_str, field))
                for attr, field in info.data.items()
            },
        )

    @app_commands.command()
    @ctx.with_context()
    async def give(
        self,
        ctx: ctx.CommandContext,
        task_name_or_alias: str,
        user_field_mapping_dsl: str | None = None,
        user: discord.User | None = None,
        list_name: str | None = None,
    ) -> None:
        member, task = ctx.services.member_task.give_to_user(
            FieldSlotStr(task_name_or_alias),
            CTX_DEFAULT if list_name is None else ListNameStr(list_name),
            bindings.mapping.field_mapping(user_field_mapping_dsl),
            user_ref.user_data(user),
        )

        await messages.success(
            ctx.interaction,
            t"{F.format(Concept.TASK)} Given",
            t"The {F.full_mention(task)} has been given to the {F.full_mention(member)} successfully!",
        )

    @app_commands.command()
    @ctx.with_context()
    async def take(
        self,
        ctx: ctx.CommandContext,
        task_name_or_alias: str,
        user: discord.User | None = None,
        list_name: str | None = None,
    ) -> None:
        member, task = ctx.services.member_task.take_from_user(
            FieldSlotStr(task_name_or_alias),
            CTX_DEFAULT if list_name is None else ListNameStr(list_name),
            user_ref.user_data(user),
        )

        await messages.success(
            ctx.interaction,
            t"{F.format(Concept.TASK)} Taken",
            t"The {F.full_mention(task)} has been taken from the {F.full_mention(member)} successfully!",
        )

    @edit_group.command(name="given")
    @ctx.with_context()
    async def edit_given(
        self,
        ctx: ctx.CommandContext,
        task_name_or_alias: str,
        new_user_field_mapping: str,
        edit_mode: FieldMappingEditModeInterfaceEnum,
        user: discord.User | None = None,
        list_name: str | None = None,
    ) -> None:
        member, task = ctx.services.member_task.edit_member_field_mapping(
            bindings.mapping.field_mapping(new_user_field_mapping),
            FieldMappingEditMode(edit_mode.value),
            user_ref.user_data(user),
            FieldSlotStr(task_name_or_alias),
            CTX_DEFAULT if list_name is None else ListNameStr(list_name),
        )

        await messages.success(
            ctx.interaction,
            t"Given {F.format(Concept.TASK)} Updated",
            t"The {F.full_mention(task)} the {F.full_mention(member)} had already given themselves was updated successfully!",
        )

    # --- Bulk --- #
    # Every file stands for one option of the normal command and is read line by line
    # exactly like it. Line n of every file belongs to the same task. Lines are verified
    # before the confirmation, and nothing is saved if any line fails.

    @bulk_group.command(name="create")
    @ctx.with_context()
    async def bulk_create(
        self,
        ctx: ctx.CommandContext,
        task_name_file: discord.Attachment,
        list_name_file: discord.Attachment,
        aliases_dsl_sequence_file: discord.Attachment,
        field_mapping_dsl_file: discord.Attachment,
    ) -> None:
        task_names = await bindings.bulk.column(
            *expr.expr_eval(t"{task_name_file}"), FieldSlotStr
        )
        lines = bindings.bulk.rows(
            task_names,
            await bindings.bulk.column(
                *expr.expr_eval(t"{list_name_file}"), ListNameStr, task_names
            ),
            await bindings.bulk.column(
                *expr.expr_eval(t"{aliases_dsl_sequence_file}"),
                # An empty line means no aliases, like "_".
                lambda line: bindings.sequence.task_aliases(line) if line else (),
                task_names,
            ),
            await bindings.bulk.column(
                *expr.expr_eval(t"{field_mapping_dsl_file}"),
                bindings.mapping.field_mapping,
                task_names,
            ),
        )

        await _run_bulk(
            ctx,
            lambda: ctx.services.task_prepare.bulk_create(lines),
            ctx.services.task.bulk_create,
            lambda _: t"Are you sure you want to create {F.string(str(len(lines)), embedded=False)} {F.format(Concept.TASK, plural=True)}?",
            t"{F.format(Concept.TASK, plural=True)} Created",
            lambda _: t"{F.string(str(len(lines)), embedded=False)} {F.format(Concept.TASK, plural=True)} were created successfully!",
        )

    @bulk_group.command(name="edit_name")
    @ctx.with_context()
    async def bulk_edit_name(
        self,
        ctx: ctx.CommandContext,
        task_name_file: discord.Attachment,
        new_task_name_file: discord.Attachment,
        list_name_file: discord.Attachment,
    ) -> None:
        task_names = await bindings.bulk.column(
            *expr.expr_eval(t"{task_name_file}"), FieldSlotStr
        )
        lines = bindings.bulk.rows(
            task_names,
            await bindings.bulk.column(
                *expr.expr_eval(t"{new_task_name_file}"), FieldSlotStr, task_names
            ),
            await bindings.bulk.column(
                *expr.expr_eval(t"{list_name_file}"), ListNameStr, task_names
            ),
        )

        await _run_bulk(
            ctx,
            lambda: ctx.services.task_prepare.bulk_edit_name(lines),
            ctx.services.task.bulk_edit_name,
            lambda prepared: t"Are you sure you want to rename {F.string(str(len(prepared.task_id_to_new_name)), embedded=False)} {F.format(Concept.TASK, plural=True)}?",
            t"{F.format(Concept.TASK)} Names Edited",
            lambda prepared: t"{F.string(str(len(prepared.task_id_to_new_name)), embedded=False)} {F.format(Concept.TASK, plural=True)} were renamed successfully!",
        )

    @bulk_group.command(name="edit_aliases")
    @ctx.with_context()
    async def bulk_edit_aliases(
        self,
        ctx: ctx.CommandContext,
        task_name_file: discord.Attachment,
        new_aliases_dsl_sequence_file: discord.Attachment,
        list_name_file: discord.Attachment,
        edit_mode: AliasEditModeInterfaceEnum,
    ) -> None:
        task_names = await bindings.bulk.column(
            *expr.expr_eval(t"{task_name_file}"), FieldSlotStr
        )
        lines = bindings.bulk.rows(
            task_names,
            await bindings.bulk.column(
                *expr.expr_eval(t"{new_aliases_dsl_sequence_file}"),
                bindings.sequence.task_aliases,
                task_names,
            ),
            await bindings.bulk.column(
                *expr.expr_eval(t"{list_name_file}"), ListNameStr, task_names
            ),
        )

        await _run_bulk(
            ctx,
            lambda: ctx.services.task_prepare.bulk_edit_aliases(
                AliasEditMode(edit_mode.value), lines
            ),
            ctx.services.task.bulk_edit_aliases,
            lambda prepared: t"Are you sure you want to edit the aliases of {F.string(str(len(prepared.tasks)), embedded=False)} {F.format(Concept.TASK, plural=True)}?",
            t"{F.format(Concept.TASK)} Aliases Edited",
            lambda prepared: t"The aliases of {F.string(str(len(prepared.tasks)), embedded=False)} {F.format(Concept.TASK, plural=True)} were edited successfully!",
        )

    @bulk_group.command(name="edit_field_mapping")
    @ctx.with_context()
    async def bulk_edit_field_mapping(
        self,
        ctx: ctx.CommandContext,
        task_name_file: discord.Attachment,
        list_name_file: discord.Attachment,
        new_field_mapping_dsl_file: discord.Attachment,
        edit_mode: FieldMappingEditModeInterfaceEnum,
    ) -> None:
        task_names = await bindings.bulk.column(
            *expr.expr_eval(t"{task_name_file}"), FieldSlotStr
        )
        lines = bindings.bulk.rows(
            task_names,
            await bindings.bulk.column(
                *expr.expr_eval(t"{list_name_file}"), ListNameStr, task_names
            ),
            await bindings.bulk.column(
                *expr.expr_eval(t"{new_field_mapping_dsl_file}"),
                bindings.mapping.field_mapping,
                task_names,
            ),
        )

        await _run_bulk(
            ctx,
            lambda: ctx.services.task_prepare.bulk_edit_field_mapping(
                FieldMappingEditMode(edit_mode.value), lines
            ),
            ctx.services.task.bulk_edit_field_mapping,
            lambda prepared: t"Are you sure you want to edit the field mapping of {F.string(str(len(prepared.tasks)), embedded=False)} {F.format(Concept.TASK, plural=True)}?",
            t"{F.format(Concept.TASK)} {F.format(Concept.FIELD_MAPPING, plural=True)} Edited",
            lambda prepared: t"The field mapping of {F.string(str(len(prepared.tasks)), embedded=False)} {F.format(Concept.TASK, plural=True)} was edited successfully!",
        )

    @bulk_group.command(name="give")
    @ctx.with_context()
    async def bulk_give(
        self,
        ctx: ctx.CommandContext,
        task_name_or_alias_file: discord.Attachment,
        user_field_mapping_dsl_file: discord.Attachment | None = None,
        user: discord.User | None = None,
        list_name_file: discord.Attachment | None = None,
    ) -> None:
        task_syns = await bindings.bulk.column(
            *expr.expr_eval(t"{task_name_or_alias_file}"), FieldSlotStr
        )
        lines = bindings.bulk.rows(
            task_syns,
            await bindings.bulk.optional_column(
                *expr.expr_eval(t"{user_field_mapping_dsl_file}"),
                bindings.mapping.field_mapping,
                bindings.mapping.field_mapping(None),
                task_syns,
            ),
            await _list_name_column(list_name_file, task_syns),
        )

        await _run_bulk(
            ctx,
            lambda: ctx.services.member_task_prepare.bulk_give_to_user(
                user_ref.user_data(user), lines
            ),
            lambda prepared: ctx.services.member_task.bulk_give_to_user(prepared[0]),
            lambda _: t"Are you sure you want to give {F.string(str(len(lines)), embedded=False)} {F.format(Concept.TASK, plural=True)}?",
            t"{F.format(Concept.TASK, plural=True)} Given",
            lambda prepared: t"{F.string(str(len(lines)), embedded=False)} {F.format(Concept.TASK, plural=True)} have been given to the {F.full_mention(prepared[1])} successfully!",
        )

    @bulk_group.command(name="take")
    @ctx.with_context()
    async def bulk_take(
        self,
        ctx: ctx.CommandContext,
        task_name_or_alias_file: discord.Attachment,
        user: discord.User | None = None,
        list_name_file: discord.Attachment | None = None,
    ) -> None:
        task_syns = await bindings.bulk.column(
            *expr.expr_eval(t"{task_name_or_alias_file}"), FieldSlotStr
        )
        lines = bindings.bulk.rows(
            task_syns, await _list_name_column(list_name_file, task_syns)
        )

        await _run_bulk(
            ctx,
            lambda: ctx.services.member_task_prepare.bulk_take_from_user(
                user_ref.user_data(user), lines
            ),
            lambda prepared: ctx.services.member_task.bulk_take_from_user(prepared[0]),
            lambda _: t"Are you sure you want to take {F.string(str(len(lines)), embedded=False)} {F.format(Concept.TASK, plural=True)}?",
            t"{F.format(Concept.TASK, plural=True)} Taken",
            lambda prepared: t"{F.string(str(len(lines)), embedded=False)} {F.format(Concept.TASK, plural=True)} have been taken from the {F.full_mention(prepared[1])} successfully!",
        )

    @bulk_group.command(name="edit_given")
    @ctx.with_context()
    async def bulk_edit_given(
        self,
        ctx: ctx.CommandContext,
        task_name_or_alias_file: discord.Attachment,
        new_user_field_mapping_file: discord.Attachment,
        edit_mode: FieldMappingEditModeInterfaceEnum,
        user: discord.User | None = None,
        list_name_file: discord.Attachment | None = None,
    ) -> None:
        task_syns = await bindings.bulk.column(
            *expr.expr_eval(t"{task_name_or_alias_file}"), FieldSlotStr
        )
        lines = bindings.bulk.rows(
            task_syns,
            await bindings.bulk.column(
                *expr.expr_eval(t"{new_user_field_mapping_file}"),
                bindings.mapping.field_mapping,
                task_syns,
            ),
            await _list_name_column(list_name_file, task_syns),
        )

        await _run_bulk(
            ctx,
            lambda: ctx.services.member_task_prepare.bulk_edit_member_field_mapping(
                FieldMappingEditMode(edit_mode.value), user_ref.user_data(user), lines
            ),
            lambda prepared: ctx.services.member_task.bulk_edit_member_field_mapping(
                prepared[0]
            ),
            lambda prepared: t"Are you sure you want to update {F.string(str(len(prepared[0].member_tasks)), embedded=False)} given {F.format(Concept.TASK, plural=True)}?",
            t"Given {F.format(Concept.TASK, plural=True)} Updated",
            lambda prepared: t"{F.string(str(len(prepared[0].member_tasks)), embedded=False)} {F.format(Concept.TASK, plural=True)} the {F.full_mention(prepared[1])} had already given themselves were updated successfully!",
        )


class TasksDiscordInterface(
    BaseDiscordInterface,
    command_group_name=groups.concept_to_command_group_name(Concept.TASK, plural=True),
):
    @app_commands.command()
    @ctx.with_context()
    async def browse(
        self,
        ctx: ctx.CommandContext,
        filter_dsl: str | None = None,
        sort_dsl: str | None = None,
        yield_dsl_sequence: str | None = None,
        list_name: str | None = None,
    ) -> None:
        summaries = ctx.services.task_query.get_summaries(
            bindings.filter.filter(filter_dsl),
            bindings.sort.sorts(sort_dsl),
            bindings.sequence.yield_(yield_dsl_sequence),
            CTX_DEFAULT if list_name is None else ListNameStr(list_name),
        )

        await messages.object_browse(
            ctx.interaction,
            Concept.TASK,
            {
                str(attr.name): tuple(
                    tuple(map(formatting.typed_slot_to_str, field)) for field in fields
                )
                for attr, fields in summaries.items()
            },
        )

    # --- Member Task --- #

    @app_commands.command()
    @ctx.with_context()
    async def browse_user(
        self,
        ctx: ctx.CommandContext,
        user: discord.User | None = None,
        filter_dsl: str | None = None,
        sort_dsl: str | None = None,
        yield_dsl_sequence: str | None = None,
        list_name: str | None = None,
    ) -> None:
        summaries = ctx.services.member_task_query.get_summaries(
            bindings.filter.filter(filter_dsl),
            bindings.sort.sorts(sort_dsl),
            bindings.sequence.yield_(yield_dsl_sequence),
            user_ref.user_data(user),
            CTX_DEFAULT if list_name is None else ListNameStr(list_name),
        )

        await messages.object_browse(
            ctx.interaction,
            Concept.TASK,
            {
                str(attr.name): tuple(
                    tuple(map(formatting.typed_slot_to_str, field)) for field in fields
                )
                for attr, fields in summaries.items()
            },
        )

    @app_commands.command()
    @ctx.with_context()
    async def browse_missing(
        self,
        ctx: ctx.CommandContext,
        user: discord.User | None = None,
        filter_dsl: str | None = None,
        sort_dsl: str | None = None,
        yield_dsl_sequence: str | None = None,
        list_name: str | None = None,
    ) -> None:
        summaries = ctx.services.member_task_query.get_summaries_missing(
            bindings.filter.filter(filter_dsl),
            bindings.sort.sorts(sort_dsl),
            bindings.sequence.yield_(yield_dsl_sequence),
            user_ref.user_data(user),
            CTX_DEFAULT if list_name is None else ListNameStr(list_name),
        )

        await messages.object_browse(
            ctx.interaction,
            Concept.TASK,
            {
                str(attr.name): tuple(
                    tuple(map(formatting.typed_slot_to_str, field)) for field in fields
                )
                for attr, fields in summaries.items()
            },
        )


async def _list_name_column(
    list_name_file: discord.Attachment | None,
    like: bindings.bulk.Column[t.Any],
) -> bindings.bulk.Column[ListNameStr | CTX_DEFAULT]:
    """Like the optional list_name option, the selected or default list without it."""

    return await bindings.bulk.optional_column(
        *expr.expr_eval(t"{list_name_file}"), ListNameStr, CTX_DEFAULT, like
    )


async def _run_bulk[P](
    ctx: ctx.CommandContext,
    prepare: t.Callable[[], P],
    write: t.Callable[[P], object],
    question: t.Callable[[P], Template],
    success_header: Template,
    success_body: t.Callable[[P], Template],
) -> None:
    """The steps every bulk command shares: every line is verified before the
    confirmation, and again once confirmed, right before it is written.
    """

    message = await messages.bulk_confirmation(ctx.interaction, question(prepare()))

    if message is None:
        return

    ctx.commit()

    prepared = prepare()

    write(prepared)

    await messages.bulk_success(message, success_header, success_body(prepared))
