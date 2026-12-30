from pathlib import Path

from fastapi.testclient import TestClient

from industrial_inspection.api import Settings, create_app
from industrial_inspection.cli import main


def test_metadata_and_filters(dataset: Path, manifest: Path, tmp_path: Path) -> None:
    path = tmp_path / "events.sqlite3"
    folder = tmp_path / "models"
    main(["fit", "--root", str(dataset), "--manifest", str(manifest), "--output", str(folder)])
    config = Settings(models_dir=folder, database=path)
    with TestClient(create_app(config)) as client:
        assert client.get("/api/v1/history").json()["total"] == 0
        for file in (dataset / "part/test").glob("*/*.png"):
            response = client.post(
                "/api/v1/predict?model=part/spatial-rgb-v1",
                content=file.read_bytes(),
                headers={"Content-Type": "image/png"},
            )
            assert response.status_code == 200
    with TestClient(create_app(config)) as client:
        page = client.get("/api/v1/history?limit=1&offset=1").json()
        assert page["total"] == 2 and page["alarms"] == 1
        assert sum(page["distribution"]) == 2
        assert len(page["events"]) == 1
        assert "mask" not in page["events"][0]
        model = page["detectors"][0]
        params = {"model": model, "alarm": "true"}
        assert client.get("/api/v1/history", params=params).json()["total"] == 1
        assert client.get("/api/v1/history", params={"model": "' OR 1=1"}).json()["total"] == 0
        export = client.get("/api/v1/history.csv", params=params)
        assert len(export.text.splitlines()) == 2
        assert "artifact_sha256" in export.text
        assert b"PNG" not in path.read_bytes()
