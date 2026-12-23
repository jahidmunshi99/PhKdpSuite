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


@pytest.fixture
def test_user_id():
    """Creates a plain "user" role account and returns its id -- for tests of Stage 6's
    user-scoped behaviour (AI settings, report/build ownership) that need a real users.id to
    attach rows to, rather than an arbitrary int that happens to satisfy SQLite's default
    (non-enforced) foreign keys."""
    from app.db import session_scope
    from app.models import User

    with session_scope() as s:
        user = User(email="test-user@example.com", password_hash="x", role="user", plan="free")
        s.add(user)
        s.flush()
        return user.id
