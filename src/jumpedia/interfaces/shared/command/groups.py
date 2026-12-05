from discord import app_commands

from jumpedia.domain.enums.concept import Concept
from jumpedia.interfaces.shared.message.formatting import FormattableForms


def concept_to_command_group_name(concept: Concept, *, plural: bool) -> str:
    forms = FormattableForms.from_formattable(concept)

    return (forms.plural if plural else forms.singular).replace(" ", "_")


def create_edit_group() -> app_commands.Group:
    return app_commands.Group(name="edit", description="...")


def create_bulk_group() -> app_commands.Group:
    return app_commands.Group(name="bulk", description="...")
