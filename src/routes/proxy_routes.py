from fastapi import APIRouter, Request
from src.services.proxy_service import forward_request

router = APIRouter()

@router.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"])
async def proxy(request: Request, path: str):
    return await forward_request(request, path)
