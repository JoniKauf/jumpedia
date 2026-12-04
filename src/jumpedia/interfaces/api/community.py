

from fastapi import APIRouter, Depends

from jumpedia.domain.enums.concept import Concept
from jumpedia.interfaces.api.base import BaseApiInterface
from jumpedia.interfaces.shared.command import groups


class CommunityApiInterface:
    def __init__(self) -> None:
        self.router = APIRouter(prefix="/community", tags=["Community"])
        self.router.add_api_route("/info", self.info, methods=["GET"])
    
    async def info(
        self,
        ctx: ApiInterfacesServices = Depends(get_api_context),
        community_name: str | None = None,
    ):
        