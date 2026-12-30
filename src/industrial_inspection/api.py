"""HTTP interface for the inspection service."""

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from industrial_inspection.inference import (
    FORMATS,
    MAX_BYTES,
    ModelInfo,
    Prediction,
    decode,
    load_models,
)

Environment = Literal["development", "test", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="INSPECTION_")

    models_dir: Path | None = None
    weights: Path | None = None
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
    detectors = {}
    gate = asyncio.Lock()
    logger = logging.getLogger("uvicorn.error")

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        detectors.update(load_models(config.models_dir, config.weights))
        yield
        detectors.clear()

    app = FastAPI(
        lifespan=lifespan,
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

    @app.get("/api/v1/models")
    def models() -> list[ModelInfo]:
        return [detector.info for detector in detectors.values()]

    @app.post(
        "/api/v1/predict",
        responses={code: {"model": ErrorResponse} for code in (400, 404, 413, 415, 422, 503)},
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {
                    mime: {"schema": {"type": "string", "format": "binary"}} for mime in FORMATS
                },
            }
        },
    )
    async def predict(request: Request, model: str = "") -> Prediction:
        """Send raw PNG or JPEG bytes with the model ID returned by the catalog."""
        if not detectors:
            raise HTTPException(503, "No inspection model loaded.")
        if model not in detectors:
            raise HTTPException(404, "Unknown inspection model.")
        mime = request.headers.get("content-type", "").split(";")[0].lower()
        if mime not in FORMATS:
            raise HTTPException(415, "Use image/png or image/jpeg.")
        if gate.locked():
            raise HTTPException(503, "Inspector busy. Retry shortly.")
        async with gate:
            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > MAX_BYTES:
                    raise HTTPException(413, "Maximum file size is 10 MiB.")
                body.extend(chunk)
            if not body:
                raise HTTPException(400, "Image body required.")
            try:
                image = await run_in_threadpool(decode, bytes(body), mime)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            start = perf_counter()
            result = await run_in_threadpool(detectors[model].predict, image)
            logger.info(
                json.dumps(
                    dict(
                        event="inspection",
                        model=model,
                        elapsed_ms=round((perf_counter() - start) * 1000, 2),
                    )
                )
            )
            return result

    return app
