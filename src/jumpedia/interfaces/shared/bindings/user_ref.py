import typing as t

import discord

from jumpedia.domain.sentinels.default import CTX_DEFAULT
from jumpedia.domain.typing.common import ID
from jumpedia.domain.typing.user import UserID
from jumpedia.domain.value_objects.user import UserNameStr
from jumpedia.services.dtos.user import BasicUserData


@t.overload
def user_data(user: discord.User) -> BasicUserData:
    pass


@t.overload
def user_data(user: None) -> CTX_DEFAULT:
    pass


def user_data(user: discord.User | None) -> BasicUserData | CTX_DEFAULT:
    return (
        CTX_DEFAULT
        if user is None
        else BasicUserData(UserID(ID(user.id)), UserNameStr(user.name))
    )
