from fastapi import APIRouter


class BaseApiInterface:
    def __init__(self) -> None:
        router = APIRouter(prefix="/community", tags=["Community"])
