import sys
import tempfile
import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from map_mcp.bootstrap import ensure_paths
ensure_paths()

@pytest.fixture(scope="session", autouse=True)
def setup_service_dbs():
    tmp_dir = tempfile.mkdtemp()
    os.environ["ASSIGNMENT_SERVICE_DB"] = os.path.join(tmp_dir, "assignment.db")
    os.environ["TASK_SERVICE_DB"] = os.path.join(tmp_dir, "task.db")
    os.environ["PLATFORM_SERVICE_DB"] = os.path.join(tmp_dir, "platform.db")
    os.environ["ASSIGNMENT_SERVICE_SINK"] = os.path.join(tmp_dir, "assignment.jsonl")
    os.environ["TASK_SERVICE_SINK"] = os.path.join(tmp_dir, "task.jsonl")
    os.environ["PLATFORM_SERVICE_SINK"] = os.path.join(tmp_dir, "platform.jsonl")
    yield tmp_dir

@pytest.fixture
def assignment_app():
    from assignment_service.main import create_app
    from services.common.outbox_dispatcher import JsonlFileSink
    return create_app(db_path=os.environ["ASSIGNMENT_SERVICE_DB"], sink=JsonlFileSink(os.environ["ASSIGNMENT_SERVICE_SINK"]))

@pytest.fixture
def task_app():
    from task_service.main import create_app
    from services.common.outbox_dispatcher import JsonlFileSink
    return create_app(db_path=os.environ["TASK_SERVICE_DB"], sink=JsonlFileSink(os.environ["TASK_SERVICE_SINK"]))

@pytest.fixture
def platform_app():
    from platform_service.main import create_app
    from services.common.outbox_dispatcher import JsonlFileSink
    return create_app(db_path=os.environ["PLATFORM_SERVICE_DB"], sink=JsonlFileSink(os.environ["PLATFORM_SERVICE_SINK"]))

@pytest.fixture
def assignment_client(assignment_app):
    with TestClient(assignment_app) as client:
        yield client

@pytest.fixture
def task_client(task_app):
    with TestClient(task_app) as client:
        yield client

@pytest.fixture
def platform_client(platform_app):
    with TestClient(platform_app) as client:
        yield client
