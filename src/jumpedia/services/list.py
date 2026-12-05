import typing as t
from dataclasses import dataclass

from jumpedia.domain.entities.community import CommunityEntity
from jumpedia.domain.entities.list import ListEntity
from jumpedia.domain.entities.member import MemberEntity
from jumpedia.domain.enums.attribute import AttributeKind, AttributeType
from jumpedia.domain.enums.concept import Concept
from jumpedia.domain.enums.rank import CommunityRank
from jumpedia.domain.errors.business import (
    CountLimitReached,
    NoDefaultSelectedList,
    NotFoundByName,
    SynAlreadyTaken,
)
from jumpedia.domain.sentinels.default import CTX_DEFAULT
from jumpedia.domain.value_objects.attribute import KindedAttributeDefaultProperties
from jumpedia.domain.value_objects.community import CommunityNameStr
from jumpedia.domain.value_objects.list import ListNameStr

lazy from jumpedia.repositories.attribute import AttributeRepository
from jumpedia.repositories.dtos.attribute import AttributeInsert
from jumpedia.repositories.dtos.list import ListInsert

lazy from jumpedia.repositories.list import ListRepository
lazy from jumpedia.repositories.task import TaskRepository
lazy from jumpedia.services.community import CommunityAccessService
from jumpedia.services.contexts import AnyInteractionContextT
lazy from jumpedia.services.dtos.list import ListInfo, ListSummary, PreparedDeleteList
lazy from jumpedia.services.internal.permission import PermissionService
lazy from jumpedia.services.member import MemberAccessService


@dataclass(frozen=True, slots=True, eq=False)
class ListService:
    _ctx: AnyInteractionContextT

    _attribute_repository: AttributeRepository
    _list_repository: ListRepository

    _list_access_service: ListAccessService
    _permission_service: PermissionService

    def create(self, name: ListNameStr) -> ListEntity:
        community = self._ctx.community()

        self._permission_service.ensure_community_rank(CommunityRank.ADMINISTRATOR)

        list_count = self._list_repository.count_by_community(community.community_id)

        if list_count >= community.limits.community_list_count_max:
            raise CountLimitReached(
                Concept.LIST, community.limits.community_list_count_max
            )

        if existing := self._list_repository.get_by_community_and_name(
            community.community_id, name
        ):
            raise SynAlreadyTaken(existing, name, False, False)

        lst = self._list_repository.create(ListInsert(community.community_id, name))

        # Create kinded attributes
        for attr in KindedAttributeDefaultProperties.DEFAULTS:
            self._attribute_repository.create(
                AttributeInsert(
                    lst.list_id,
                    attr.name,
                    attr.kind.type,
                    attr.kind,
                    attr.field_config,
                    attr.position,
                )
            )

        return lst

    def delete(self, prepared: PreparedDeleteList) -> None:
        self._list_repository.delete(prepared.list_id)

    def edit_name(
        self, current_name: ListNameStr, new_name: ListNameStr
    ) -> ListNameStr:
        _, lst = self._list_access_service.get_convenient(CTX_DEFAULT, current_name)

        self._permission_service.ensure_community_rank(CommunityRank.ADMINISTRATOR)

        name_taken_lst = self._list_repository.get_by_community_and_name(
            lst.community_id, new_name
        )

        if name_taken_lst is not None:
            raise SynAlreadyTaken(name_taken_lst, lst.name, False, False)

        self._list_repository.update(ListEntity(lst.key, lst.community_id, new_name))

        return lst.name


@dataclass(frozen=True, slots=True, eq=False)
class ListPrepareService:
    _list_access_service: ListAccessService
    _permission_service: PermissionService

    def delete(
        self, name: ListNameStr
    ) -> tuple[PreparedDeleteList, CommunityEntity, ListEntity]:
        community, lst = self._list_access_service.get_convenient(CTX_DEFAULT, name)

        self._permission_service.ensure_community_rank(CommunityRank.ADMINISTRATOR)

        return PreparedDeleteList(lst.list_id), community, lst


@dataclass(frozen=True, slots=True, eq=False)
class ListQueryService:
    _attribute_repository: AttributeRepository
    _list_repository: ListRepository
    _task_repository: TaskRepository

    _community_access_service: CommunityAccessService
    _list_access_service: ListAccessService

    def get_info(self, name: ListNameStr) -> ListInfo:
        community, lst = self._list_access_service.get_convenient(CTX_DEFAULT, name)

        attributes = self._attribute_repository.get_all_by_list_id_ordered_by_position(
            lst.list_id, AttributeType.ALL, AttributeKind.ALL
        )
        task_count = self._task_repository.count_by_list(lst.list_id)
        is_default = community.default_selected_list_id == lst.list_id

        return ListInfo(
            lst,
            attributes=tuple(attributes),
            task_count=task_count,
            is_default_selected_list=is_default,
        )

    def get_summaries(self) -> tuple[ListSummary, ...]:
        community = self._community_access_service.get_convenient(CTX_DEFAULT)

        lists = self._list_repository.get_all_by_community(community.community_id)

        attributes_by_list = (
            self._attribute_repository.get_grouped_by_list_id_ordered_by_position(
                community.community_id
            )
        )

        task_counts = self._task_repository.count_grouped_by_list_id(
            community.community_id,
        )

        default_list_id = community.default_selected_list_id

        return tuple(
            ListSummary(
                name=lst.name,
                attributes=tuple(attributes_by_list.get(lst.list_id, ())),
                task_count=task_counts.get(lst.list_id, 0),
                is_default_selected_list=(lst.list_id == default_list_id),
            )
            for lst in lists
        )


@dataclass(frozen=True, slots=True, eq=False)
class ListAccessService[ListDefaultT: (CTX_DEFAULT, t.Never) = t.Never]:
    # The TypeVar allows to easily differenciate statically if we allow for a default
    # list or if it must always be explicitly stated.

    _ctx: AnyInteractionContextT

    _list_repository: ListRepository

    _community_access_service: CommunityAccessService

    def get_by_community_and_name_or_raise(
        self, community: CommunityEntity, name: ListNameStr
    ) -> ListEntity:
        lst = self._list_repository.get_by_community_and_name(
            community.community_id, name
        )

        if lst is None:
            raise NotFoundByName(Concept.LIST, name)

        return lst

    def get_convenient(
        self,
        community_name: CommunityNameStr | CTX_DEFAULT,
        list_name: ListNameStr | ListDefaultT,
    ) -> tuple[CommunityEntity, ListEntity]:
        community = self._community_access_service.get_convenient(community_name)

        lst: ListEntity

        if list_name is CTX_DEFAULT:
            lst = self._ctx.priority_list()
        else:
            lst = self.get_by_community_and_name_or_raise(community, list_name)

        return (community, lst)

    def get_convenient_many(
        self, list_names: t.Collection[ListNameStr | CTX_DEFAULT]
    ) -> tuple[CommunityEntity, dict[ListNameStr | CTX_DEFAULT, ListEntity]]:
        """Every named list in one query. A name without a list is left out, so the
        line naming it can fail with `get_named_or_raise`.
        """

        res: dict[ListNameStr | CTX_DEFAULT, ListEntity] = {}

        if CTX_DEFAULT in list_names:
            res[CTX_DEFAULT] = self._ctx.priority_list()

        res.update(
            self._list_repository.get_by_community_and_names(
                self._ctx.community().community_id,
                tuple(name for name in list_names if name is not CTX_DEFAULT),
            )
        )

        return (self._ctx.community(), res)

    def get_named_or_raise(
        self,
        lists: t.Mapping[ListNameStr | CTX_DEFAULT, ListEntity],
        list_name: ListNameStr | CTX_DEFAULT,
    ) -> ListEntity:
        lst = lists.get(list_name)

        if lst is None:
            raise NotFoundByName(Concept.LIST, list_name)

        return lst
