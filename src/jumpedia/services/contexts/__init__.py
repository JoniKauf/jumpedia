from dataclasses import dataclass, field

from jumpedia.domain.entities.community import CommunityEntity
from jumpedia.domain.entities.list import ListEntity
from jumpedia.domain.entities.member import MemberEntity
from jumpedia.domain.entities.user import UserEntity
from jumpedia.domain.enums.rank import ServerRank
from jumpedia.domain.errors.business import NoDefaultSelectedList, NotInCommunity
from jumpedia.domain.errors.internal import ListMustBeSpecified
from jumpedia.domain.typing.community import CommunityID
from jumpedia.domain.typing.member import MemberID
from jumpedia.domain.typing.server import ServerID
from jumpedia.domain.typing.user import UserID
import typing as t

_UNFETCHED = sentinel("_UNFETCHED")

# All contexts should be as lazy as possible. They should also share as much of
# the same api as possible. All fields should therefore be protected and fetchable
# via a method of the same name (without _ prefix) as in any other context this
# same variable could be expensive (e.g db lookup). 

# Information for Discord commands
@dataclass(frozen=True, slots=True)
class DiscordInteractionContext:
    @dataclass(slots=True)
    class _Cache:
        community: CommunityEntity | _UNFETCHED | None = field(init=False, default=_UNFETCHED)
        member: MemberEntity | _UNFETCHED | None = field(init=False, default=_UNFETCHED)
        priority_list: ListEntity | _UNFETCHED | None = field(init=False, default=_UNFETCHED)

    # For every Discord interaction we want to save the user. This has the side effect
    # that we always have the user object.
    _user: UserEntity
    _server_id: ServerID
    _server_rank: ServerRank

    _get_community: t.Callable[[DiscordInteractionContext], CommunityEntity | None]
    _get_member: t.Callable[[DiscordInteractionContext], MemberEntity | None]
    _get_priority_list: t.Callable[[DiscordInteractionContext], ListEntity | None]

    _cache: _Cache = field(init=False, default_factory=_Cache)

    def user(self) -> UserEntity:
        return self._user

    def server_id(self) -> ServerID:
        return self._server_id

    def server_rank(self) -> ServerRank:
        return self._server_rank

    @t.overload
    def community(self, *, optional: t.Literal[False] = ...) -> CommunityEntity:
        pass

    @t.overload
    def community(self, *, optional: t.Literal[True]) -> CommunityEntity | None:
        pass

    def community(self, *, optional: bool = False) -> CommunityEntity | None:
        if self._cache.community is _UNFETCHED:
            self._cache.community = self._get_community(self)

        if not optional and self._cache.community is None:
            raise NotInCommunity()
        
        return self._cache.community

    @t.overload
    def member(self, *, optional: t.Literal[False] = ...) -> MemberEntity:
        pass

    @t.overload
    def member(self, *, optional: t.Literal[True]) -> MemberEntity | None:
        pass

    def member(self, *, optional: bool = False) -> MemberEntity | None:
        if self._cache.member is _UNFETCHED:
            self._cache.member = self._get_member(self)

        if not optional and self._cache.member is None:
            raise NotInCommunity()
        
        return self._cache.member

    @t.overload
    def member_id(self, *, optional: t.Literal[False] = ...) -> MemberEntity:
        pass

    @t.overload
    def member_id(self, *, optional: t.Literal[True]) -> MemberEntity | None:
        pass

    def member_id(self, *, optional: bool = False) -> MemberEntity | None:
        return self.member(optional=optional)

    @t.overload
    def priority_list(self, *, optional: t.Literal[False] = ...) -> ListEntity:
        pass

    @t.overload
    def priority_list(self, *, optional: t.Literal[True]) -> ListEntity | None:
        pass

    def priority_list(self, *, optional: bool = False) -> ListEntity | None:
        if self._cache.priority_list is _UNFETCHED:
            self._cache.priority_list = self._get_priority_list(self)

        if not optional and self._cache.priority_list is None:
            raise NoDefaultSelectedList(self.community())

        return self._cache.priority_list



# Information for the API
@dataclass(frozen=True, slots=True)
class ApiInteractionContext:
    @dataclass(slots=True)
    class _Cache:
        user: UserEntity | _UNFETCHED = field(init=False, default=_UNFETCHED)
        community: CommunityEntity | _UNFETCHED = field(init=False, default=_UNFETCHED)
        member: MemberEntity | _UNFETCHED = field(init=False, default=_UNFETCHED)

    _member_id: MemberID  

    _get_user: t.Callable[[ApiInteractionContext], UserEntity]
    _get_community: t.Callable[[ApiInteractionContext], CommunityEntity]
    _get_member: t.Callable[[ApiInteractionContext], MemberEntity]
    
    _cache: _Cache = field(init=False, default_factory=_Cache)
        
    def user(self) -> UserEntity:
        if self._cache.user is _UNFETCHED:
            self._cache.user = self._get_user(self)

        return self._cache.user

    def community(self, *, optional: bool = False) -> CommunityEntity:
        if self._cache.community is _UNFETCHED:
            self._cache.community = self._get_community(self)

        return self._cache.community

    def member(self, *, optional: bool = False) -> MemberEntity:
        if self._cache.member is _UNFETCHED:
            self._cache.member = self._get_member(self)

        return self._cache.member

    def member_id(self, *, optional: bool = False) -> MemberID:
        return self._member_id

    @t.overload
    def priority_list(self, *, optional: t.Literal[False] = ...) -> t.Never:
        pass

    @t.overload
    def priority_list(self, *, optional: t.Literal[True]) -> t.Never:
        pass

    def priority_list(self, *, optional: bool = False) -> t.Never:
        # For the api the list must always be specified explicitly for clarity's sake.
        # If this function is called, something was programmed wrong.
        raise ListMustBeSpecified()
        
type AnyInteractionContextT = DiscordInteractionContext | ApiInteractionContext

