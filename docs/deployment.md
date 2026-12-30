# Local container deployment

Use Docker with Linux containers and Compose v2. From the repository root run

```sh
docker compose up --build --wait
```

Open [Axial on port 8080](http://127.0.0.1:8080). The API image fits a synthetic flange detector during build and copies only its model into the runtime image. No training happens on startup. To generate matching inputs on your host use the [demo script](api.md#local-demo). With no host Python installation, build the fixture stage and copy its output instead.

```sh
docker build --target builder -f deploy/api.Dockerfile -t axial-fixture .
docker create --name axial-fixture-copy axial-fixture
docker cp axial-fixture-copy:/demo/images ./demo-images
docker rm axial-fixture-copy
```

Inspect `synthetic_flange/test/gouge/gouge.png` from the generated images. Check `curl http://127.0.0.1:8080/api/v1/health`, `docker compose ps` and `docker compose logs api` for diagnostics. Run `docker compose down` to stop. Metadata persists in the named history volume.

Nginx serves the production Vite build, proxies same-origin API requests and disables request and response buffering for uploads. Only the dashboard binds a loopback port. The API runs as a non-root user with a single worker. CPU-only startup needs no external model registry. The build needs network access for base images and locked dependencies. Base image tags can move. Pin reviewed digests in a controlled deployment.

## Use fitted models

Keep models outside the build context. For example, create a local `artifacts/override.yaml` with this service override. Host paths are relative to the first Compose file.

```yaml
services:
  api:
    build:
      args:
        PATCHCORE: "true"
    environment:
      INSPECTION_MODELS_DIR: /models
      INSPECTION_WEIGHTS: /weights/resnet18-f37072fd.pth
    volumes:
      - ./artifacts/patch-v1:/models:ro
      - ./artifacts/resnet18-f37072fd.pth:/weights/resnet18-f37072fd.pth:ro
```

Run `docker compose -f compose.yaml -f artifacts/override.yaml up --build --wait` after [fitting](patchcore.md). For spatial models omit the build argument, checkpoint variable and checkpoint mount. Make files readable to UID 10001. Ensure the directory contains only trusted detector archives. Recreate the dashboard when replacing the API so Nginx resolves the current upstream.

The default stack is scoped to a local demonstration. Before broader use, add access control, TLS, admission limits, retention rules, backups, structured log collection and validation on the target line. No container registry upload is required.
