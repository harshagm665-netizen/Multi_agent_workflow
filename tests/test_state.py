"""Additional state store tests for uncovered paths."""

import json
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from state import StateStore


@pytest.fixture
def temp_store():
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        store = StateStore("state/test_state.json", backup_count=3)
        store.path = base / "state" / "test_state.json"
        store.backup_dir = base / "state" / ".backups"
        store._writer.path = store.path
        yield store


class TestStateStoreEdgeCases:
    def test_get_with_default(self, temp_store):
        assert temp_store.get("nonexistent", 42) == 42

    def test_get_existing_key(self, temp_store):
        temp_store.set("key", "value")
        assert temp_store.get("key") == "value"

    def test_set_and_get(self, temp_store):
        temp_store.set("name", "nexus")
        assert temp_store.get("name") == "nexus"

    def test_merge_updates(self, temp_store):
        temp_store.merge({"a": 1, "b": 2})
        data = temp_store.read()
        assert data.get("a") == 1
        assert data.get("b") == 2

    def test_list_backups_empty(self, temp_store):
        assert temp_store.list_backups() == []

    def test_list_backups_after_write(self, temp_store):
        temp_store.write({"data": "test"})
        backups = temp_store.list_backups()
        assert len(backups) >= 1
        assert "version" in backups[0]
        assert "size_bytes" in backups[0]

    def test_restore_nonexistent_version(self, temp_store):
        assert temp_store.restore(999) is False

    def test_restore_existing_version(self, temp_store):
        temp_store.write({"data": "v1"})
        temp_store.write({"data": "v2"})
        assert temp_store.restore(1) is True
        data = temp_store.read(force=True)
        assert data.get("data") == "v1"

    def test_version_increments(self, temp_store):
        temp_store.write({"v": 1})
        v1 = temp_store.read()["_meta"]["version"]
        temp_store.write({"v": 2})
        v2 = temp_store.read()["_meta"]["version"]
        assert v2 == v1 + 1

    def test_cache_invalidation(self, temp_store):
        temp_store.write({"x": 1})
        assert temp_store.read()["x"] == 1
        temp_store.invalidate_cache()
        temp_store._cache = {"x": 99}
        result = temp_store.read()
        assert result["x"] == 1

    def test_backup_rotation(self, temp_store):
        for i in range(20):
            temp_store.write({"i": i})
        backups = temp_store.list_backups()
        assert len(backups) <= 3

    def test_mutate_thread_safe(self, temp_store):
        import threading

        def increment():
            for _ in range(10):
                temp_store.mutate(lambda d: {**d, "counter": d.get("counter", 0) + 1})

        threads = [threading.Thread(target=increment) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert temp_store.read()["counter"] == 50

    def test_recover_from_corrupted_state(self, temp_store):
        temp_store.write({"safe": "data"})
        with open(temp_store.path, "w") as f:
            f.write("{corrupted_json")
        data = temp_store.read(force=True)
        assert data.get("safe") == "data"

    def test_version_extraction_edge_case(self, temp_store):
        store = temp_store
        store.backup_dir.mkdir(parents=True, exist_ok=True)
        bad = store.backup_dir / "test.vinvalid.bak"
        bad.write_text(json.dumps({"a": 1}))
        store.write({"b": 2})
        backups = store.list_backups()
        assert len(backups) >= 1

    def test_cache_hit(self, temp_store):
        temp_store.write({"cached": True})
        data1 = temp_store.read()
        data2 = temp_store.read()
        assert data2 is data1
