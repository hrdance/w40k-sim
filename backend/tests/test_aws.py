import dataclasses

from fastapi.testclient import TestClient

from tests.conftest import no_fetch
from tests.data.test_remote import FakeS3
from w40k.api.main import create_app
from w40k.aws import refresh as refresh_lambda
from w40k.data import remote
from w40k.data.refresh import refresh


def test_refresh_handler_builds_and_uploads(settings, tmp_path, monkeypatch):
    s3 = FakeS3(tmp_path / "s3")
    monkeypatch.setattr(remote, "_client", lambda client: s3)
    monkeypatch.setattr(refresh_lambda, "refresh",
                        lambda s, d, force=False: refresh(s, d, force=force, fetch=no_fetch))
    monkeypatch.setenv("W40K_DATA_DIR", str(settings.data_dir))
    monkeypatch.setenv("W40K_DB_S3_URI", "s3://bucket/unit-db")

    result = refresh_lambda.handler({}, None)

    assert result == {"updated": True, "source_stamp": "2026-11-23 01:43:36", "unit_count": 3}
    assert "unit-db/w40k.db" in s3.uploads


def test_api_pulls_database_from_s3_at_startup(settings, tmp_path, monkeypatch):
    # Build and upload a database, as the refresh job would.
    s3 = FakeS3(tmp_path / "s3")
    monkeypatch.setattr(remote, "_client", lambda client: s3)
    builder = dataclasses.replace(settings, db_s3_uri="s3://bucket/unit-db")
    from w40k.db.session import Database

    db = Database(builder.db_dir)
    remote.sync(builder, db, run_refresh=lambda s, d: refresh(s, d, fetch=no_fetch))
    db.close()

    api_settings = dataclasses.replace(builder, data_dir=tmp_path / "api")
    with TestClient(create_app(api_settings)) as client:
        body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["data"]["unit_count"] == 3


def function_url_event(method: str, path: str, body: str | None = None) -> dict:
    """A minimal Lambda function URL (payload v2) request."""
    host = "example.lambda-url.eu-west-2.on.aws"
    return {
        "version": "2.0", "routeKey": "$default", "rawPath": path, "rawQueryString": "",
        "headers": {"host": host, "content-type": "application/json"},
        "requestContext": {
            "http": {"method": method, "path": path, "protocol": "HTTP/1.1",
                     "sourceIp": "203.0.113.1", "userAgent": "test"},
            "domainName": host, "stage": "$default", "requestId": "id", "accountId": "anon",
            "apiId": "example", "time": "", "timeEpoch": 0,
        },
        "body": body, "isBase64Encoded": False,
    }


def test_lambda_api_handler_serves_pulled_database(settings, tmp_path, monkeypatch):
    import importlib
    import json

    s3 = FakeS3(tmp_path / "s3")
    monkeypatch.setattr(remote, "_client", lambda client: s3)
    builder = dataclasses.replace(settings, db_s3_uri="s3://bucket/unit-db")
    from w40k.db.session import Database

    db = Database(builder.db_dir)
    remote.sync(builder, db, run_refresh=lambda s, d: refresh(s, d, fetch=no_fetch))
    db.close()

    # A cold start: the modules are imported fresh with the Lambda settings.
    monkeypatch.setenv("W40K_DATA_DIR", str(tmp_path / "lambda"))
    monkeypatch.setenv("W40K_DB_S3_URI", "s3://bucket/unit-db")
    monkeypatch.setenv("W40K_REFRESH_ENABLED", "false")
    import w40k.api.main
    import w40k.aws.api

    importlib.reload(w40k.api.main)
    lambda_api = importlib.reload(w40k.aws.api)
    try:
        resp = lambda_api.handler(function_url_event("GET", "/api/factions"), object())
        assert resp["statusCode"] == 200
        assert "Test Force" in {f["name"] for f in json.loads(resp["body"])}
    finally:
        lambda_api.app.state.db.close()


def test_api_starts_without_shared_database(settings, tmp_path, monkeypatch):
    monkeypatch.setattr(remote, "_client", lambda client: FakeS3(tmp_path / "s3"))
    api_settings = dataclasses.replace(settings, data_dir=tmp_path / "api",
                                       db_s3_uri="s3://bucket/unit-db")
    with TestClient(create_app(api_settings)) as client:
        assert client.get("/api/health").json()["status"] == "loading"
        assert client.get("/api/factions").status_code == 503
