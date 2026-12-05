from dataclasses import dataclass

from sqlalchemy.orm import Session

from jumpedia.domain.errors.business import InvalidApiKey
from jumpedia.domain.typing.member import MemberID
from jumpedia.domain.value_objects.api_key import NakedApiKey
from jumpedia.interfaces.api.ctx.services import ApiInterfacesServices


from jumpedia.domain.typing.common import ID
from jumpedia.domain.typing.server import ServerID
from jumpedia.domain.typing.user import UserID
from jumpedia.domain.value_objects.user import UserNameStr
from jumpedia.repositories.api_key import ApiKeyRepository
from jumpedia.repositories.attribute import AttributeRepository
from jumpedia.repositories.collection_entry import CollectionEntryRepository
from jumpedia.repositories.community import CommunityRepository
from jumpedia.repositories.dtos.user import UserInsert
from jumpedia.repositories.field_slot import FieldSlotRepository
from jumpedia.repositories.list import ListRepository
from jumpedia.repositories.member import MemberRepository
from jumpedia.repositories.member_field_slot import MemberFieldSlotRepository
from jumpedia.repositories.member_task import MemberTaskRepository
from jumpedia.repositories.server import ServerRepository
from jumpedia.repositories.task import TaskRepository
from jumpedia.repositories.user import UserRepository
from jumpedia.services.api import ApiService
from jumpedia.services.attribute import (
    AttributeAccessService,
    AttributePrepareService,
    AttributeQueryService,
    AttributeService,
)
from jumpedia.services.community import (
    CommunityAccessService,
    CommunityPrepareService,
    CommunityQueryService,
    CommunityService,
)
from jumpedia.services.contexts import ApiInteractionContext, DiscordInteractionContext
from jumpedia.services.internal.collection import CollectionBuildService
from jumpedia.services.internal.edit_mode import EditModeService
from jumpedia.services.internal.field_mapping import (
    FieldMappingBuildService,
    FieldMappingExtractionService,
    FieldMappingService,
    FieldMappingTransformationService,
)
from jumpedia.services.internal.permission import PermissionService
from jumpedia.services.internal.slot_type import SlotTypeService
from jumpedia.services.internal.strs import StrsService
from jumpedia.services.list import (
    ListAccessService,
    ListPrepareService,
    ListQueryService,
    ListService,
)
from jumpedia.services.member import (
    MemberAccessService,
    MemberExistenceService,
    MemberQueryService,
    MemberService,
)
from jumpedia.services.member_task import (
    MemberTaskAccessService,
    MemberTaskPrepareService,
    MemberTaskQueryService,
    MemberTaskService,
)
from jumpedia.services.server import ServerService
from jumpedia.services.task import (
    TaskAccessService,
    TaskPrepareService,
    TaskQueryService,
    TaskService,
)
from jumpedia.services.user import UserAccessService, UserExistenceService, UserService


def _create_api_interfaces_services_object(
    session: Session, naked_api_key: NakedApiKey
) -> ApiInterfacesServices:
    api_key_repository = ApiKeyRepository(session)

    api_key = api_key_repository.get_by_hash(naked_api_key.hash)

    if api_key is None:
        raise InvalidApiKey()

    attribute_repository = AttributeRepository(session)
    collection_entry_repository = CollectionEntryRepository(session)
    community_repository = CommunityRepository(session)
    field_slot_repository = FieldSlotRepository(session)
    list_repository = ListRepository(session)
    member_repository = MemberRepository(session)
    member_field_slot_repository = MemberFieldSlotRepository(session)
    member_task_repository = MemberTaskRepository(session)
    task_repository = TaskRepository(session)
    user_repository = UserRepository(session)
    server_repository = ServerRepository(session)

    user_existence_service = UserExistenceService(user_repository)

    ctx = ApiInteractionContext(
        api_key.member_id,
        lambda ctx: user_repository.get_by_user_id_or_raise(ctx.member().user_id),
        lambda ctx: community_repository.get_by_community_id_or_raise(
            ctx.member().community_id
        ),
        lambda ctx: member_repository.get_by_member_id_or_raise(ctx.member_id()),
    )

    member_existence_service = MemberExistenceService(
        member_repository, user_existence_service
    )
    permission_service = PermissionService(ctx)
    member_access_service = MemberAccessService(
        ctx,
        member_repository,
        community_access_service,
        member_existence_service,
        permission_service,
        user_access_service,
        user_existence_service,
    )
    list_access_service = ListAccessService(list_repository, member_access_service)
    attribute_access_service = AttributeAccessService(
        ctx, attribute_repository, list_access_service
    )
    slot_type_service = SlotTypeService()
    strs_service = StrsService()
    collection_build_service = CollectionBuildService(slot_type_service, strs_service)
    edit_mode_service = EditModeService(strs_service)
    field_mapping_extraction_service = FieldMappingExtractionService()
    field_mapping_transformation_service = FieldMappingTransformationService(
        slot_type_service
    )
    task_access_service = TaskAccessService(
        task_repository, edit_mode_service, list_access_service, strs_service
    )
    member_task_access_service = MemberTaskAccessService(
        member_task_repository, member_access_service, task_access_service
    )
    field_mapping_service = FieldMappingService(
        attribute_repository,
        collection_entry_repository,
        field_slot_repository,
        member_field_slot_repository,
        member_repository,
        member_task_repository,
        task_repository,
        list_access_service,
        field_mapping_extraction_service,
        field_mapping_transformation_service,
        member_access_service,
        member_task_access_service,
        slot_type_service,
        task_access_service,
    )
    field_mapping_build_service = FieldMappingBuildService(
        edit_mode_service, slot_type_service
    )

    api_key_service = ApiService(
        api_key_repository,
        community_access_service,
        member_access_service,
        permission_service,
    )
    attribute_prepare_service = AttributePrepareService(
        attribute_access_service, permission_service
    )
    attribute_service = AttributeService(
        attribute_repository,
        collection_entry_repository,
        field_slot_repository,
        task_repository,
        attribute_access_service,
        collection_build_service,
        edit_mode_service,
        list_access_service,
        permission_service,
        strs_service,
    )
    attribute_query_service = AttributeQueryService(
        attribute_repository,
        collection_entry_repository,
        attribute_access_service,
        list_access_service,
        member_access_service,
    )
    list_service = ListService(
        attribute_repository,
        list_repository,
        list_access_service,
        member_access_service,
        permission_service,
    )
    community_prepare_service = CommunityPrepareService(
        member_access_service, permission_service
    )
    community_service = CommunityService(
        ctx,
        community_repository,
        server_repository,
        list_access_service,
        list_service,
        member_access_service,
        member_existence_service,
        permission_service,
        user_existence_service,
    )
    community_query_service = CommunityQueryService(
        community_repository,
        list_repository,
        member_repository,
        task_repository,
        community_access_service,
    )
    list_prepare_service = ListPrepareService(list_access_service, permission_service)
    list_query_service = ListQueryService(
        attribute_repository,
        list_repository,
        task_repository,
        community_access_service,
        list_access_service,
    )
    member_service = MemberService(
        member_repository,
        list_access_service,
        member_access_service,
        member_existence_service,
        permission_service,
        user_existence_service,
    )
    member_query_service = MemberQueryService(
        ctx,
        community_repository,
        list_repository,
        member_existence_service,
        user_access_service,
    )
    member_task_service = MemberTaskService(
        attribute_repository,
        collection_entry_repository,
        member_field_slot_repository,
        member_task_repository,
        field_mapping_build_service,
        member_access_service,
        task_access_service,
    )
    member_task_prepare_service = MemberTaskPrepareService(
        attribute_repository,
        collection_entry_repository,
        member_field_slot_repository,
        member_task_repository,
        task_repository,
        field_mapping_build_service,
        list_access_service,
        member_access_service,
        task_access_service,
    )
    member_task_query_service = MemberTaskQueryService(field_mapping_service)
    server_service = ServerService(
        ctx,
        community_repository,
        server_repository,
        community_access_service,
        permission_service,
    )
    task_prepare_service = TaskPrepareService(
        attribute_repository,
        collection_entry_repository,
        field_slot_repository,
        task_repository,
        field_mapping_build_service,
        list_access_service,
        permission_service,
        strs_service,
        task_access_service,
    )
    task_service = TaskService(
        attribute_repository,
        collection_entry_repository,
        field_slot_repository,
        task_repository,
        edit_mode_service,
        field_mapping_build_service,
        list_access_service,
        permission_service,
        strs_service,
        task_access_service,
    )
    task_query_service = TaskQueryService(field_mapping_service)
    user_service = UserService(
        user_repository, permission_service, user_existence_service
    )

    return ApiInterfacesServices(
        attribute=attribute_service,
        attribute_prepare=attribute_prepare_service,
        attribute_query=attribute_query_service,
        community=community_service,
        community_prepare=community_prepare_service,
        community_query=community_query_service,
        list=list_service,
        list_prepare=list_prepare_service,
        list_query=list_query_service,
        member=member_service,
        member_query=member_query_service,
        member_task=member_task_service,
        member_task_prepare=member_task_prepare_service,
        member_task_query=member_task_query_service,
        task=task_service,
        task_prepare=task_prepare_service,
        task_query=task_query_service,
        user=user_service,
    )
