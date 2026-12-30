"""HTTP interface for the inspection service."""

from importlib.metadata import version
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict
from starlette.exceptions import HTTPException

Environment = Literal["development", "test", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="INSPECTION_")

    environment: Environment = "development"


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    version: str
    environment: Environment


class ErrorResponse(BaseModel):
    status: int
    message: str


def create_app(settings: Settings | None = None) -> FastAPI:
    """Validate configuration once when the service starts."""
    config = settings or Settings()
    app = FastAPI(
        title="Industrial Visual Inspection",
        version=version("industrial-inspection"),
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException) -> JSONResponse:
        error = ErrorResponse(status=exc.status_code, message=str(exc.detail))
        return JSONResponse(error.model_dump(), status_code=exc.status_code, headers=exc.headers)

    @app.get("/api/v1/health", tags=["service"])
    async def health(response: Response) -> Health:
        """Report process liveness independently of any inspection model."""
        response.headers["Cache-Control"] = "no-store"
        return Health(version=app.version, environment=config.environment)

    return app
