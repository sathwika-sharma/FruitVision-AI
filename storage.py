import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from filelock import FileLock


class DataStore:
    """Tiny JSON-backed store.

    Structure:
    {
      "users": {"alice": {"password_hash": "...", "created_at": "..."}},
      "detections": {"alice": [ {detection}, ... ] }
    }
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = FileLock(str(self.path) + ".lock")
        if not self.path.exists():
            self._write({"users": {}, "detections": {}})

    def _read(self) -> Dict[str, Any]:
        with self.lock:
            try:
                raw = self.path.read_text(encoding="utf-8")
                data = json.loads(raw) if raw.strip() else {}
            except (OSError, json.JSONDecodeError):
                data = {}

            data.setdefault("users", {})
            data.setdefault("detections", {})
            return data

    def _write(self, data: Dict[str, Any]) -> None:
        with self.lock:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self.path)

    # Users
    def user_exists(self, username: str) -> bool:
        data = self._read()
        return username in data["users"]

    def get_user(self, username: str) -> Optional[Dict[str, Any]]:
        data = self._read()
        return data["users"].get(username)

    def create_user(self, username: str, password_hash: str, created_at: str) -> None:
        data = self._read()
        if username in data["users"]:
            raise ValueError("User already exists")
        data["users"][username] = {
            "password_hash": password_hash,
            "created_at": created_at,
        }
        data["detections"].setdefault(username, [])
        self._write(data)

    # Detections
    def add_detection(self, username: str, detection: Dict[str, Any]) -> None:
        data = self._read()
        data["detections"].setdefault(username, [])
        data["detections"][username].append(detection)
        self._write(data)

    def get_detections(self, username: str) -> List[Dict[str, Any]]:
        data = self._read()
        return list(data["detections"].get(username, []))

    def delete_detection(self, username: str, detection_id: str) -> bool:
        data = self._read()
        items = data["detections"].get(username, [])
        before = len(items)
        items = [d for d in items if d.get("id") != detection_id]
        if len(items) == before:
            return False
        data["detections"][username] = items
        self._write(data)
        return True

    def clear_history(self, username: str) -> None:
        data = self._read()
        data["detections"].setdefault(username, [])
        data["detections"][username] = []
        self._write(data)
