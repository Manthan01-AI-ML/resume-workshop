import os

from fastapi.testclient import TestClient
from google.cloud.firestore import Client
import pytest

from app import create_app


@pytest.fixture
def browser():
    if not os.getenv("FIRESTORE_EMULATOR_HOST"):
        pytest.fail("Set FIRESTORE_EMULATOR_HOST to the local emulator before running these tests.")
    with TestClient(create_app(Client(project="demo-careerflow-test")), follow_redirects=False) as client:
        yield client
