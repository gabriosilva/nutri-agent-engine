from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings, logger
from app.core.database import session_manager
from app.filters.path_filter import PathFilter
from app.routes import auth, patients, messages, payments
import uvicorn

# Import WhatsApp event handlers to register them with the event bus
import app.services.whatsapp_events


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    if session_manager._engine is not None:
        await session_manager.close()


app = FastAPI(title="Nutri Agent Engine", openapi_url=settings.OPENAPI_URL)

origins = [origin.strip() for origin in settings.CORS_ORIGINS.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


ignore_paths = {"/health", "/docs", "/openapi.json", "/redoc", "/"}

uvicorn_access_logger = logging.getLogger("uvicorn.access")
uvicorn_access_logger.addFilter(PathFilter(exclude_paths=ignore_paths))


@app.middleware("http")
async def log_requests(request: Request, call_next):
    if request.url.path in ignore_paths:
        return await call_next(request)
    client_ip = request.client.host
    logger.info(
        f"Incoming Request: {request.method} {request.url.path} from IP: {client_ip}"
    )

    response = await call_next(request)

    logger.info(
        f"Outgoing Response: {request.method} {request.url.path} with status {response.status_code}"
    )
    return response


app.include_router(auth.router)
app.include_router(patients.router)
app.include_router(messages.router)
app.include_router(payments.router)


@app.get("/")
def read_root():
    return {"status": "ok"}
