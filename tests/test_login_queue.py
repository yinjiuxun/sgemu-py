import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data.login_queue import LoginQueue


def test_add_and_check() -> None:
    q = LoginQueue(ttl_seconds=60.0)
    q.add("127.0.0.1", "abc123")
    uid, ok = q.check("127.0.0.1")
    assert ok and uid == "abc123"


def test_expiry() -> None:
    q = LoginQueue(ttl_seconds=0.1)
    q.add("127.0.0.1", "abc123")
    time.sleep(0.2)
    _, ok = q.check("127.0.0.1")
    assert not ok
