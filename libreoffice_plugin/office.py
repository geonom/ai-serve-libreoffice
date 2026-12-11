"""LibreOffice with Nelson, headless: started from vendor/lo (setup.sh unpacked it there) with the plugin's own profile
(Nelson listens on 127.0.0.1:NELSON_PORT and wants the token in nelson.token), and spoken to over MCP. Your own
LibreOffice and its profile are never touched."""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

HERE = Path(__file__).resolve().parent.parent
NELSON_PORT = int(os.environ.get("NELSON_PORT", "8114"))


class OfficeError(RuntimeError):
    pass


def _soffice() -> Path:
    found = sorted((HERE / "vendor" / "lo" / "opt").glob("libreoffice*/program/soffice"))
    if not found:
        raise OfficeError("LibreOffice isn't set up yet -- run setup.sh")
    return found[-1]


class Office:
    def __init__(self):
        self.proc: Optional[subprocess.Popen] = None
        self._lock = asyncio.Lock()
        self._rid = 0

    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def _token(self) -> str:
        return (HERE / "nelson.token").read_text().strip()

    def start(self) -> None:
        if self.running():
            return
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONHOME", "PYTHONPATH")}
        log = open(HERE / "office.log", "ab")
        self.proc = subprocess.Popen([str(_soffice()), "--headless", "--invisible", "--norestore", "--nologo",
                                      "--nodefault", f"-env:UserInstallation=file://{HERE / 'profile'}"],
                                     env=env, stdout=log, stderr=subprocess.STDOUT, cwd=HERE, start_new_session=True)

    def stop(self) -> None:
        if self.running():
            self.proc.terminate()
            try:
                self.proc.wait(15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    async def request(self, method: str, params: Dict[str, Any], timeout: float = 120.0) -> Dict[str, Any]:
        async with self._lock:
            self.start()
            self._rid += 1
            body = {"jsonrpc": "2.0", "id": self._rid, "method": method, "params": params}
            headers = {"Authorization": f"Bearer {self._token()}", "Accept": "application/json, text/event-stream"}
            async with httpx.AsyncClient(timeout=timeout, trust_env=False) as c:
                for attempt in range(90):            # LibreOffice may still be starting (first start ~10 s)
                    try:
                        r = await c.post(f"http://127.0.0.1:{NELSON_PORT}/mcp", json=body, headers=headers)
                        break
                    except httpx.TransportError:
                        if not self.running():
                            raise OfficeError("LibreOffice stopped -- see office.log")
                        await asyncio.sleep(1.0)
                else:
                    raise OfficeError("LibreOffice didn't start in time")
        if r.status_code != 200:
            raise OfficeError(f"LibreOffice answered {r.status_code}")
        text = r.text
        if r.headers.get("content-type", "").startswith("text/event-stream"):
            text = next((l[5:].strip() for l in text.splitlines() if l.startswith("data:")), "{}")
        msg = json.loads(text)
        if "error" in msg:
            raise OfficeError(msg["error"].get("message", "failed"))
        return msg["result"]

    async def tools(self) -> List[Dict[str, Any]]:
        return (await self.request("tools/list", {})).get("tools", [])

    async def call(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        return await self.request("tools/call", {"name": name, "arguments": arguments})
