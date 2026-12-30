"""HTTP interface for the inspection service."""

import asyncio
import csv
import json
import logging
import sqlite3
from contextlib import asynccontextmanager
from importlib.metadata import version
from io import StringIO
from pathlib import Path
from time import perf_counter
from typing import Literal

from fastapi import FastAPI, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from industrial_inspection.history import Event, History, Summary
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

    database: Path | None = Path("artifacts/inspections.sqlite3")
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
    history: History | None = None
    detectors = {}
    gate = asyncio.Lock()
    logger = logging.getLogger("uvicorn.error")

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        nonlocal history
        history = History(config.database) if config.database else None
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
            if history:
                await run_in_threadpool(history.add, result)
            return result

    @app.exception_handler(sqlite3.Error)
    async def storage_error(_request: Request, _error: sqlite3.Error) -> JSONResponse:
        return JSONResponse(
            {"status": 503, "message": "Inspection storage unavailable."}, status_code=503
        )

    @app.get("/api/v1/history")
    def records(
        model: str = "",
        alarm: bool | None = None,
        offset: int = Query(0, ge=0, le=100000000),
        limit: int = Query(20, ge=1, le=100),
    ) -> Summary:
        if not history:
            raise HTTPException(503, "History disabled.")
        return history.read(model, alarm, offset, limit)

    @app.get("/api/v1/history.csv", response_class=Response)
    def export(model: str = "", alarm: bool | None = None) -> Response:
        if not history:
            raise HTTPException(503, "History disabled.")
        report = history.read(model, alarm, limit=10000)
        if report.total > 10000:
            raise HTTPException(413, "Narrow the selection to 10,000 records or fewer.")
        stream = StringIO()
        writer = csv.DictWriter(stream, fieldnames=list(Event.model_fields))
        writer.writeheader()
        for event in report.events:
            writer.writerow(event.model_dump())
        return Response(
            stream.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=inspections.csv"},
        )

    return app
