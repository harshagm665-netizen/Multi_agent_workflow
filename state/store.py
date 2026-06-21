"""Crash-safe, atomic, versioned state persistence.

Usage:
    from state import StateStore

    store = StateStore("state/workflow_state.json")
    data = store.read()
    data["current_phase"] = 6
    store.write(data)

Atomic write protocol:
    1. Write to temporary file in same directory
    2. fsync the temporary file
    3. Atomic rename (os.replace) over target

This guarantees: if the process crashes at any point, the original
file is either intact or the temp file is safely removable.
"""

import json
import logging
import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_BACKUP_COUNT = 5


class AtomicWriter:
    """Atomic file writer. Write to temp → fsync → rename."""

    def __init__(self, path: Path, backup_count: int = DEFAULT_BACKUP_COUNT):
        self.path = path.resolve()
        self.backup_count = backup_count
        self._lock = threading.Lock()

    def write(self, data: str, encoding: str = "utf-8") -> None:
        with self._lock:
            self._write_atomic(data, encoding)

    def _write_atomic(self, data: str, encoding: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

        fd, tmp_path = tempfile.mkstemp(
            dir=str(self.path.parent),
            prefix=".tmp_",
            suffix=".json",
        )
        tmp_path = Path(tmp_path)

        try:
            raw = data.encode(encoding)
            os.write(fd, raw)
            os.fsync(fd)
            os.close(fd)
            fd = None

            tmp_path.replace(self.path)

        except Exception:
            if fd is not None:
                os.close(fd)
            if tmp_path.exists():
                tmp_path.unlink()
            raise

    def read(self, encoding: str = "utf-8") -> Optional[str]:
        if not self.path.exists():
            return None
        try:
            return self.path.read_text(encoding=encoding)
        except (OSError, UnicodeDecodeError) as e:
            logger.error(f"Failed to read {self.path}: {e}")
            return None

    def exists(self) -> bool:
        return self.path.exists()


class StateStore:
    """Versioned, crash-safe state store with backup rotation."""

    def __init__(self, rel_path: str, backup_count: int = DEFAULT_BACKUP_COUNT):
        self.path = BASE_DIR / rel_path
        self.backup_dir = self.path.parent / ".backups"
        self.backup_count = backup_count
        self._writer = AtomicWriter(self.path, backup_count)
        self._lock = threading.Lock()
        self._cache: Optional[dict[str, Any]] = None
        self._cache_valid = False
        self._cache_mtime = 0.0

    def read(self, force: bool = False) -> dict[str, Any]:
        current_mtime = self.path.stat().st_mtime if self.path.exists() else 0.0
        if self._cache_valid and not force and self._cache_mtime == current_mtime:
            return self._cache

        raw = self._writer.read()
        if raw is None:
            self._cache = {}
            self._cache_valid = True
            return self._cache

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            logger.error(f"Corrupted state file {self.path}: {e}")
            recovered = self._recover_from_backup()
            if recovered is not None:
                logger.info("Recovered state from backup")
                data = recovered
            else:
                logger.warning("No valid backup found, starting fresh")
                data = {}
                self._create_backup(raw)

        self._cache = data
        self._cache_valid = True
        self._cache_mtime = self.path.stat().st_mtime if self.path.exists() else 0.0
        return data

    def write(self, data: dict[str, Any]) -> None:
        with self._lock:
            self._write_internal(data)

    def _write_internal(self, data: dict[str, Any]) -> None:
        prev_version = 0
        if self._cache_valid and self._cache is not None:
            prev_version = self._cache.get("_meta", {}).get("version", 0)

        data["_meta"] = {
            "version": prev_version + 1,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        raw = json.dumps(data, indent=2, ensure_ascii=False, default=str)

        self._create_backup(raw)
        self._writer.write(raw)

        self._cache = data
        self._cache_valid = True
        self._cache_mtime = self.path.stat().st_mtime if self.path.exists() else 0.0

    def _create_backup(self, raw: str) -> None:
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        version = self._get_next_version()
        backup_path = self.backup_dir / f"{self.path.stem}.v{version:04d}.{timestamp}.bak"
        AtomicWriter(backup_path).write(raw)
        self._rotate_backups()

    def _get_next_version(self) -> int:
        if not self.backup_dir.exists():
            return 1
        existing = list(self.backup_dir.glob(f"{self.path.stem}.v*.bak"))
        if not existing:
            return 1
        versions = []
        for p in existing:
            try:
                v = int(p.stem.split(".v")[1].split(".")[0])
                versions.append(v)
            except (IndexError, ValueError):
                continue
        return max(versions) + 1 if versions else 1

    def _rotate_backups(self) -> None:
        if not self.backup_dir.exists():
            return
        backups = sorted(
            self.backup_dir.glob(f"{self.path.stem}.v*.bak"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for old in backups[self.backup_count:]:
            try:
                old.unlink()
            except OSError:
                pass

    def _recover_from_backup(self) -> Optional[dict[str, Any]]:
        if not self.backup_dir.exists():
            return None
        backups = sorted(
            self.backup_dir.glob(f"{self.path.stem}.v*.bak"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for backup in backups:
            try:
                raw = backup.read_text(encoding="utf-8")
                return json.loads(raw)
            except (OSError, json.JSONDecodeError):
                continue
        return None

    def list_backups(self) -> list[dict[str, Any]]:
        if not self.backup_dir.exists():
            return []
        backups = sorted(
            self.backup_dir.glob(f"{self.path.stem}.v*.bak"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        result = []
        for bp in backups:
            try:
                raw = bp.read_text(encoding="utf-8")
                data = json.loads(raw)
                meta = data.get("_meta", {})
                result.append({
                    "path": str(bp),
                    "version": meta.get("version", "?"),
                    "updated_at": meta.get("updated_at", "?"),
                    "size_bytes": bp.stat().st_size,
                })
            except (OSError, json.JSONDecodeError):
                result.append({
                    "path": str(bp),
                    "version": "corrupted",
                    "updated_at": "unknown",
                    "size_bytes": bp.stat().st_size,
                })
        return result

    def restore(self, version: int) -> bool:
        if not self.backup_dir.exists():
            return False
        pattern = f"{self.path.stem}.v{version:04d}.*.bak"
        matches = sorted(self.backup_dir.glob(pattern), key=lambda p: p.stat().st_mtime)
        if not matches:
            logger.error(f"No backup found for version {version}")
            return False
        try:
            raw = matches[-1].read_text(encoding="utf-8")
            self._writer.write(raw)
            self._cache = json.loads(raw)
            self._cache_valid = True
            logger.info(f"Restored {self.path} from version {version}")
            return True
        except (OSError, json.JSONDecodeError) as e:
            logger.error(f"Failed to restore version {version}: {e}")
            return False

    def invalidate_cache(self) -> None:
        self._cache_valid = False

    def mutate(self, updater) -> dict[str, Any]:
        with self._lock:
            data = self.read(force=True)
            data = updater(data)
            self._write_internal(data)
            return data

    def get(self, key: str, default: Any = None) -> Any:
        return self.read().get(key, default)

    def set(self, key: str, value: Any) -> None:
        def updater(data):
            data[key] = value
            return data
        self.mutate(updater)

    def merge(self, updates: dict[str, Any]) -> dict[str, Any]:
        def updater(data):
            data.update(updates)
            return data
        return self.mutate(updater)
