from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import load_settings


@pytest.fixture()
def test_settings():
    return replace(load_settings(), db_path=":memory:", routing_provider="demo")


@pytest.fixture()
def client(test_settings):
    app = create_app(settings=test_settings)
    with TestClient(app) as c:
        yield c
