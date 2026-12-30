FROM python:3.12-slim AS builder
WORKDIR /app
RUN pip install --no-cache-dir uv==0.14.0
COPY pyproject.toml uv.lock README.md ./
COPY src src
ARG PATCHCORE=false
RUN if [ "$PATCHCORE" = "true" ]; then set -- --extra patchcore; fi && \
    uv sync --locked --no-dev --no-editable "$@"
COPY configs configs
COPY scripts/demo.py scripts/demo.py
RUN .venv/bin/python scripts/demo.py --output /demo

FROM python:3.12-slim
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /demo/models /demo/models
RUN mkdir /state && chown 10001:10001 /state
ENV PATH="/app/.venv/bin:$PATH" INSPECTION_ENVIRONMENT=production \
    INSPECTION_MODELS_DIR=/demo/models INSPECTION_DATABASE=/state/inspections.sqlite3
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --retries=6 CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health',timeout=3)"]
CMD ["uvicorn","industrial_inspection.api:create_app","--factory","--host","0.0.0.0","--port","8000"]
