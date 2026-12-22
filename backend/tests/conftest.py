import os
import sys
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["MIN_REQUEST_INTERVAL"] = "0"
os.environ["MAX_REQUEST_JITTER"] = "0"
os.environ["DEBUG_DUMP_DIR"] = ""
os.environ["AUTOCOMPLETE_INTERVAL"] = "0"
os.environ["AUTOCOMPLETE_JITTER"] = "0"
os.environ["EMBEDDING_MODEL"] = "none"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fakeredis  # noqa: E402
import pytest  # noqa: E402

from app import cache  # noqa: E402
from app.db import engine, init_db  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def fresh_state():
    from app.db import Base

    Base.metadata.drop_all(engine)
    init_db(engine)
    cache.set_redis(fakeredis.FakeRedis(decode_responses=True))
    yield


@pytest.fixture
def fixture_text():
    return lambda name: (FIXTURES / name).read_text(encoding="utf-8")
