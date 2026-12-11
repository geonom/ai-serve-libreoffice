"""Files kept for ai-serve to hand on (GET /files/<id>): ai-serve's tool hub passes only text into a model's
context, so the tool's answer names the file and the bytes wait here. In memory, each for an hour, at most 100 MB."""
from __future__ import annotations

import secrets
import threading
import time
from collections import OrderedDict
from typing import Optional, Tuple

TTL_S = 3600
MAX_BYTES = 100 * 1024 * 1024


class FileStore:
    def __init__(self):
        self._files: "OrderedDict[str, Tuple[float, str, str, bytes]]" = OrderedDict()
        self._lock = threading.Lock()

    def _expire(self) -> None:
        now = time.monotonic()
        for fid in [k for k, v in self._files.items() if now - v[0] >= TTL_S]:
            del self._files[fid]
        while self._files and sum(len(v[3]) for v in self._files.values()) > MAX_BYTES:
            self._files.popitem(last=False)

    def put(self, name: str, mime: str, data: bytes) -> str:
        fid = secrets.token_urlsafe(24)
        with self._lock:
            self._files[fid] = (time.monotonic(), name, mime, data)
            self._expire()
        return fid

    def get(self, fid: str) -> Optional[Tuple[str, str, bytes]]:
        with self._lock:
            self._expire()
            v = self._files.get(fid)
        return (v[1], v[2], v[3]) if v else None
