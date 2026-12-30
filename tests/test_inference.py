import base64
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from industrial_inspection.api import Settings, create_app
from industrial_inspection.cli import main


@pytest.fixture
def inspector(dataset: Path, manifest: Path, tmp_path: Path):
    folder = tmp_path / "models"
    main(["fit", "--root", str(dataset), "--manifest", str(manifest), "--output", str(folder)])
    with TestClient(create_app(Settings(models_dir=folder, database=None))) as client:
        (folder / "part.npz").unlink()
        yield client


url = "/api/v1/predict?model=part/spatial-rgb-v1"


def test_catalog_and_prediction(inspector: TestClient, dataset: Path) -> None:
    (info,) = inspector.get("/api/v1/models").json()
    assert info["id"] == "part/spatial-rgb-v1"
    for path in (dataset / "part/test").glob("*/*.png"):
        response = inspector.post(
            url, content=path.read_bytes(), headers={"Content-Type": "image/png"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["anomalous"] == (path.parent.name != "good")
        assert data["thresholds"] == info["thresholds"]
        for key in ("mask", "overlay", "heatmap"):
            image = Image.open(BytesIO(base64.b64decode(data[key].split(",")[1])))
            assert image.size == (256, 256)


def test_unavailable() -> None:
    with TestClient(create_app(Settings(models_dir=None, database=None))) as client:
        assert client.get("/api/v1/models").json() == []
        assert client.post(url).status_code == 503


def test_bad_uploads(inspector: TestClient) -> None:
    assert inspector.post("/api/v1/predict?model=other").status_code == 404
    for mime, content, status in [
        ("text/plain", b"x", 415),
        ("image/png", b"", 400),
        ("image/png", b"invalid", 422),
        ("image/jpeg", bytes(10485761), 413),
    ]:
        response = inspector.post(url, content=content, headers={"Content-Type": mime})
        assert response.status_code == status == response.json()["status"]


def test_jpeg(inspector: TestClient) -> None:
    stream = BytesIO()
    Image.new("L", (50, 20)).save(stream, format="JPEG")
    for mime, status in [("image/png", 422), ("image/jpeg", 200)]:
        assert (
            inspector.post(
                url, content=stream.getvalue(), headers={"Content-Type": mime}
            ).status_code
            == status
        )
