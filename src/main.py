import logging
from fastapi import FastAPI
from src.routes import proxy_routes, health_routes
from src.services.redis_client import redis_client
from src.services.proxy_service import http_client

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="API Gateway Proxy")

@app.on_event("startup")
async def startup_event():
    await redis_client.connect()

@app.on_event("shutdown")
async def shutdown_event():
    await redis_client.disconnect()
    await http_client.aclose()

app.include_router(health_routes.router)
app.include_router(proxy_routes.router, prefix="/proxy")
