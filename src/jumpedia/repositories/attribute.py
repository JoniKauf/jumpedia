from string.templatelib import Template
import typing as t

from sqlalchemy import case, delete, func, or_, select, text, update
lazy from sqlalchemy.orm import InstrumentedAttribute

from jumpedia.db.base import SCHEMA_NAME
from jumpedia.db.models import AttributeAliasModel, AttributeModel, ListModel
from jumpedia.domain.entities.attribute import AttributeEntity, AttributeFieldConfig
from jumpedia.domain.enums.attribute import (
    AttributeKind,
    AttributeSlotType,
    AttributeType,
)
from jumpedia.domain.errors.internal import NotFoundById
from jumpedia.domain.typing.attribute import AnyAttributeTypeT, AttributeID
from jumpedia.domain.typing.community import CommunityID
from jumpedia.domain.typing.list import ListID
from jumpedia.domain.value_objects.attribute import AttributeSynStr
from jumpedia.domain.value_objects.position import Position
from jumpedia.domain.value_objects.string import Str
from jumpedia.infrastructure.utils import expr
from jumpedia.repositories.base import BaseRepository
from jumpedia.repositories.dtos.attribute import AttributeAliasInsert, AttributeInsert


def attribute_model_to_entity(model: AttributeModel) -> AttributeEntity[t.Any]:
    return AttributeEntity(
        key=(model.attribute_id,),
        list_id=model.list_id,
        name=AttributeSynStr._create_from_real_and_hash(model.name, model.name_hash),
        type=AttributeType(model.type),
        kind=AttributeKind.NONE if model.kind is None else AttributeKind(model.kind),
        field_config=AttributeFieldConfig(
            AttributeSlotType(model.slot_type),
            model.min_slot_count,
            model.max_slot_count,
            model.unique_slots,
        ),
        position=Position(model.position),
    )


def attribute_kind_filter(
    kinds: t.AbstractSet[AttributeKind],
):
    conditions = []

    if AttributeKind.NONE in kinds:
        conditions.append(AttributeModel.kind.is_(None))

    if normal_kinds := kinds - {AttributeKind.NONE}:
        conditions.append(AttributeModel.kind.in_(normal_kinds))

    return or_(*conditions)


class AttributeRepository(BaseRepository):
    def create[T: AnyAttributeTypeT](
        self, attribute: AttributeInsert[T]
    ) -> AttributeEntity[T]:
        obj = AttributeModel(
            list_id=attribute.list_id,
            name=attribute.name.real,
            name_hash=attribute.name.hash,
            type=attribute.type,
            kind=None if attribute.kind is AttributeKind.NONE else attribute.kind.value,
            slot_type=attribute.field_config.slot_type,
            min_slot_count=attribute.field_config.min_slot_count,
            max_slot_count=attribute.field_config.max_slot_count,
            unique_slots=attribute.field_config.unique_slots,
            position=attribute.position.value,
        )

        self._session.add(obj)
        self._session.flush()

        return attribute_model_to_entity(obj)

    def create_many_aliases(
        self, attribute_aliases: t.Iterable[AttributeAliasInsert]
    ) -> None:
        objs = tuple(
            AttributeAliasModel(
                attribute_id=attr_alias.attribute_id,
                index=attr_alias.index.value,
                list_id=attr_alias.list_id,
                alias_hash=attr_alias.alias.hash,
                alias=attr_alias.alias.real,
            )
            for attr_alias in attribute_aliases
        )

        self._session.add_all(objs)
        self._session.flush()

    def delete(self, attribute_id: AttributeID) -> None:
        obj = self._session.get(AttributeModel, attribute_id)

        if obj is None:
            raise NotFoundById(AttributeEntity, attribute_id)

        self._session.delete(obj)
        self._session.flush()

    def get_by_id(self, attribute_id: AttributeID) -> AttributeEntity | None:
        obj = self._session.get(AttributeModel, attribute_id)
        return None if obj is None else attribute_model_to_entity(obj)

    def get_all_by_list_id_ordered_by_position[T: AnyAttributeTypeT](
        self,
        list_id: ListID,
        types: t.AbstractSet[T],
        kinds: t.AbstractSet[AttributeKind],
    ) -> tuple[AttributeEntity[T], ...]:
        stmt = (
            select(AttributeModel)
            .where(
                AttributeModel.list_id == list_id,
                AttributeModel.type.in_(types),
                attribute_kind_filter(kinds),
            )
            .order_by(AttributeModel.position.asc())
        )
        objs = self._session.scalars(stmt).all()
        entities: tuple[AttributeEntity[T], ...] = tuple(
            attribute_model_to_entity(o) for o in objs
        )

        return entities

    def get_by_list_id_and_name(
        self,
        list_id: ListID,
        name: AttributeSynStr,
    ) -> AttributeEntity | None:
        stmt = select(AttributeModel).where(
            AttributeModel.list_id == list_id,
            AttributeModel.name_hash == name.hash,
        )

        obj = self._session.scalar(stmt)

        return None if obj is None else attribute_model_to_entity(obj)

    def get_first_by_list_id_and_any_syn(
        self,
        list_id: ListID,
        syns: t.Iterable[AttributeSynStr],
        exclude: AttributeID | None,
    ) -> tuple[AttributeEntity, AttributeSynStr] | None:
        syns = tuple(syns)
        norms = {syn.hash for syn in syns}

        if not norms:
            return None

        stmt = (
            select(AttributeModel, AttributeAliasModel)
            .outerjoin(
                AttributeAliasModel,
                AttributeAliasModel.attribute_id == AttributeModel.attribute_id,
            )
            .where(
                AttributeModel.list_id == list_id,
                or_(
                    AttributeModel.name_hash.in_(norms),
                    AttributeAliasModel.alias_hash.in_(norms),
                ),
            )
            .limit(1)
        )

        if exclude is not None:
            stmt = stmt.where(AttributeModel.attribute_id != exclude)

        row = self._session.execute(stmt).first()

        if row is None:
            return None

        attr_obj, alias_obj = row
        attr_obj: AttributeModel
        alias_obj: AttributeAliasModel | None

        entity = attribute_model_to_entity(attr_obj)

        if attr_obj.name_hash in norms:
            syn = AttributeSynStr._create_from_real_and_hash(
                attr_obj.name,
                attr_obj.name_hash,
            )
        else:
            assert alias_obj is not None
            syn = AttributeSynStr._create_from_real_and_hash(
                alias_obj.alias,
                alias_obj.alias_hash,
            )

        return entity, syn

    def get_by_list_id_and_syn(
        self,
        list_id: ListID,
        syn: AttributeSynStr,
    ) -> tuple[AttributeEntity, AttributeSynStr] | None:
        stmt = (
            select(AttributeModel, AttributeAliasModel)
            .outerjoin(
                AttributeAliasModel,
                AttributeAliasModel.attribute_id == AttributeModel.attribute_id,
            )
            .where(
                AttributeModel.list_id == list_id,
                or_(
                    AttributeModel.name_hash == syn.hash,
                    AttributeAliasModel.alias_hash == syn.hash,
                ),
            )
            .limit(1)
        )

        row = self._session.execute(stmt).first()

        if row is None:
            return None

        attr_obj, alias_obj = row
        attr_obj: AttributeModel
        alias_obj: AttributeAliasModel | None

        entity = attribute_model_to_entity(attr_obj)

        if attr_obj.name_hash == syn.hash:
            colliding_syn = AttributeSynStr._create_from_real_and_hash(
                attr_obj.name,
                attr_obj.name_hash,
            )
        else:
            assert alias_obj is not None
            colliding_syn = AttributeSynStr._create_from_real_and_hash(
                alias_obj.alias,
                alias_obj.alias_hash,
            )

        return entity, colliding_syn

    def get_by_list_id_and_alias(
        self,
        list_id: ListID,
        alias: Str,
    ) -> AttributeEntity | None:
        stmt = (
            select(AttributeModel)
            .join(
                AttributeAliasModel,
                AttributeAliasModel.attribute_id == AttributeModel.attribute_id,
            )
            .where(
                AttributeModel.list_id == list_id,
                AttributeAliasModel.alias_hash == alias.hash,
            )
        )

        obj = self._session.scalar(stmt)

        return None if obj is None else attribute_model_to_entity(obj)

    def get_grouped_by_list_id_ordered_by_position(
        self,
        community_id: CommunityID,
    ) -> frozendict[ListID, list[AttributeEntity]]:
        stmt = (
            select(AttributeModel)
            .join(ListModel, ListModel.list_id == AttributeModel.list_id)
            .where(ListModel.community_id == community_id)
            .order_by(ListModel.list_id.asc(), AttributeModel.position.asc())
        )

        res: dict[ListID, list[AttributeEntity]] = {}

        for obj in self._session.scalars(stmt):
            res.setdefault(obj.list_id, []).append(attribute_model_to_entity(obj))

        return frozendict(res)

    def count_by_list(self, list_id: ListID) -> int:
        stmt = (
            select(func.count())
            .select_from(AttributeModel)
            .where(AttributeModel.list_id == list_id)
        )
        return self._session.scalar(stmt) or 0

    def decrement_positions_after(self, list_id: ListID, position: Position) -> None:
        # Unique situation where we have need to decrement n positions, but all are unique
        # We use mariadbs order by which is made for this reason. Though not directly supported
        # by sqlalchemy, so we use raw sql

        def column_name(t: Template[InstrumentedAttribute]) -> str:
            return expr.expr(t).rsplit(".", 1)[-1]

        position_name = column_name(t"{AttributeModel.position}")
        
        self._session.execute(text(f"USE {SCHEMA_NAME}"))
        self._session.execute(
            text(f"""
                UPDATE {AttributeModel.__tablename__}
                SET {position_name} = {position_name} - 1
                WHERE {column_name(t"{AttributeModel.list_id}")} = :list_id
                AND {position_name} > :position
                ORDER BY {position_name} ASC
                """),
            {
                "list_id": list_id,
                "position": position.value,
            },
        )

        self._session.flush()

    def get_syn_to_attribute_by_list_id[T: AnyAttributeTypeT](
        self,
        list_id: ListID,
        types: t.AbstractSet[T],
        kinds: t.AbstractSet[AttributeKind],
    ) -> frozendict[AttributeSynStr, AttributeEntity[T]]:
        return self.get_syn_to_attribute_by_list_ids((list_id,), types, kinds).get(
            list_id, frozendict()
        )

    def get_syn_to_attribute_by_list_ids[T: AnyAttributeTypeT](
        self,
        list_ids: t.Collection[ListID],
        types: t.AbstractSet[T],
        kinds: t.AbstractSet[AttributeKind],
    ) -> dict[ListID, frozendict[AttributeSynStr, AttributeEntity[T]]]:
        stmt = (
            select(AttributeModel, AttributeAliasModel)
            .outerjoin(
                AttributeAliasModel,
                AttributeAliasModel.attribute_id == AttributeModel.attribute_id,
            )
            .where(
                AttributeModel.list_id.in_(list_ids),
                AttributeModel.type.in_(types),
                attribute_kind_filter(kinds),
            )
        )

        res: dict[ListID, dict[AttributeSynStr, AttributeEntity[T]]] = {}
        id_to_entity: dict[AttributeID, AttributeEntity[T]] = {}

        for attr_obj, alias_obj in self._session.execute(stmt):
            attr_obj: AttributeModel
            alias_obj: AttributeAliasModel | None

            entity: AttributeEntity[T] | None = id_to_entity.get(attr_obj.attribute_id)
            list_res = res.setdefault(attr_obj.list_id, {})

            if entity is None:
                entity = attribute_model_to_entity(attr_obj)
                id_to_entity[attr_obj.attribute_id] = entity
                list_res[entity.name] = entity

            if alias_obj is not None:
                list_res[
                    AttributeSynStr._create_from_real_and_hash(
                        alias_obj.alias, alias_obj.alias_hash
                    )
                ] = entity

        return {list_id: frozendict(syns) for list_id, syns in res.items()}

    def get_aliases_by_attribute_id(
        self,
        attribute_id: AttributeID,
    ) -> tuple[AttributeSynStr, ...]:
        stmt = (
            select(AttributeAliasModel)
            .where(AttributeAliasModel.attribute_id == attribute_id)
            .order_by(AttributeAliasModel.index.asc())
        )

        return tuple(
            AttributeSynStr._create_from_real_and_hash(
                obj.alias,
                obj.alias_hash,
            )
            for obj in self._session.scalars(stmt)
        )

    def get_grouped_aliases_by_list_id_ordered_by_pos(
        self,
        list_id: ListID,
        types: t.AbstractSet[AttributeType],
        kinds: t.AbstractSet[AttributeKind],
    ) -> frozendict[AttributeID, tuple[AttributeSynStr, ...]]:
        stmt = (
            select(AttributeAliasModel)
            .join(
                AttributeModel,
                AttributeModel.attribute_id == AttributeAliasModel.attribute_id,
            )
            .where(
                AttributeModel.list_id == list_id,
                AttributeModel.type.in_(types),
                attribute_kind_filter(kinds),
            )
            .order_by(AttributeModel.position.asc(), AttributeAliasModel.index.asc())
        )

        res: dict[AttributeID, list[AttributeSynStr]] = {}

        for obj in self._session.scalars(stmt):
            res.setdefault(obj.attribute_id, []).append(
                AttributeSynStr._create_from_real_and_hash(
                    obj.alias,
                    obj.alias_hash,
                )
            )

        return frozendict(
            {attribute_id: tuple(aliases) for attribute_id, aliases in res.items()}
        )

    def update_name(
        self,
        attribute_id: AttributeID,
        name: AttributeSynStr,
    ) -> None:
        obj = self._session.get(AttributeModel, attribute_id)

        if obj is None:
            raise NotFoundById(AttributeEntity, attribute_id)

        obj.name = name.real
        obj.name_hash = name.hash

        self._session.flush()

    def update_aliases(
        self,
        attribute_id: AttributeID,
        aliases: t.Iterable[AttributeAliasInsert],
    ) -> None:
        self._session.execute(
            delete(AttributeAliasModel).where(
                AttributeAliasModel.attribute_id == attribute_id,
            )
        )

        objs = tuple(
            AttributeAliasModel(
                attribute_id=attribute_id,
                index=alias.index.value,
                list_id=alias.list_id,
                alias=alias.alias.real,
                alias_hash=alias.alias.hash,
            )
            for alias in aliases
        )

        if objs:
            self._session.add_all(objs)

        self._session.flush()

    def update_min_and_max_slot_count(
        self, attribute_id: AttributeID, min_slot_count: int, max_slot_count: int
    ) -> None:
        obj = self._session.get(AttributeModel, attribute_id)

        if obj is None:
            raise NotFoundById(AttributeEntity, attribute_id)

        obj.min_slot_count = min_slot_count
        obj.max_slot_count = max_slot_count

        self._session.flush()

    def update_positions(
        self,
        list_id: ListID,
        all_ordered_attribute_ids: tuple[AttributeID, ...],
    ) -> None:
        offset = len(all_ordered_attribute_ids)

        # 1) move everything out of UNIQUE range
        self._session.execute(
            update(AttributeModel)
            .where(AttributeModel.list_id == list_id)
            .values(position=AttributeModel.position + offset)
        )

        # 2) assign final positions in one batch (CASE update)
        position_case = case(
            {
                attr_id: pos
                for pos, attr_id in enumerate(all_ordered_attribute_ids, start=1)
            },
            value=AttributeModel.attribute_id,
        )

        self._session.execute(
            update(AttributeModel)
            .where(
                AttributeModel.list_id == list_id,
                AttributeModel.attribute_id.in_(all_ordered_attribute_ids),
            )
            .values(position=position_case)
        )

        self._session.flush()
