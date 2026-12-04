import logging
import typing as t

from discord.ext import commands

from .api_key import ApiKeyInterface
from .discord.attribute import AttributeDiscordInterface, AttributesDiscordInterface
from .discord.community import CommunitiesDiscordInterface, CommunityDiscordInterface
from .discord.help import HelpDiscordInterface
from .discord.list import ListDiscordInterface, ListsDiscordInterface
from .discord.server import ServerDiscordInterface
from .discord.task import TaskDiscordInterface, TasksDiscordInterface
from .discord.user import UserDiscordInterface

logger = logging.getLogger(__name__)

PLURAL_TO_SINGULAR: t.Final = frozendict(
    {
        AttributesDiscordInterface: AttributeDiscordInterface,
        CommunitiesDiscordInterface: CommunityDiscordInterface,
        ListsDiscordInterface: ListDiscordInterface,
        TasksDiscordInterface: TaskDiscordInterface,
    }
)


async def setup(bot: commands.Bot):
    logger.info("Loading interfaces...")

    for cog in [
        ApiKeyInterface,
        AttributeDiscordInterface,
        AttributesDiscordInterface,
        CommunityDiscordInterface,
        CommunitiesDiscordInterface,
        HelpDiscordInterface,
        ListDiscordInterface,
        ListsDiscordInterface,
        ServerDiscordInterface,
        TaskDiscordInterface,
        TasksDiscordInterface,
        UserDiscordInterface,
    ]:
        logger.info(f"Loading interface {cog.__name__}...")
        await bot.add_cog(cog(bot))

    logger.info("All interfaces loaded!")
