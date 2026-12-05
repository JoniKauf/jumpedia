import typing as t

from discord.ext import commands


class DiscordInterfaceMeta(commands.CogMeta):
    """CogMeta subclass to force a group name to be specified for all instances of this metaclass."""

    def __new__(
        mcls,
        name: str,
        bases: tuple[type, ...],
        namespace: dict[str, t.Any],
        *,
        command_group_name: str,
        **kwargs: t.Any,
    ):
        return super().__new__(
            mcls, name, bases, namespace, group_name=command_group_name, **kwargs
        )


class BaseDiscordInterface(
    commands.GroupCog, metaclass=DiscordInterfaceMeta, command_group_name="base"
):
    def __init__(self, bot: commands.Bot) -> None:
        super().__init__()
        self.bot = bot
