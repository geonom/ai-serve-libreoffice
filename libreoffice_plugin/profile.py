"""Nelson's settings in the plugin's own LibreOffice profile (registrymodifications.xcu): it listens on 127.0.0.1 at
the plugin's port and wants the plugin's token; its config API, debug API and tunnels stay off (Nelson's own defaults,
written down so a changed default can't open them). Run by setup.sh: python -m libreoffice_plugin.profile <profile>
<port> <token file>. Tests: tests/test_profile.py."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

SETTINGS = (  # (node, property, value)
    ("/org.nelson.http.http/http", "enabled", "true"),
    ("/org.nelson.http.http/http", "host", "127.0.0.1"),
    ("/org.nelson.http.http/http", "enable_config_api", "false"),
    ("/org.nelson.http.http/http", "use_ssl", "false"),
    ("/org.nelson.http.http/http", "allowed_origins", ""),
    ("/org.nelson.debug.debug/debug", "enable_api", "false"),
    ("/org.nelson.tunnel.tunnel/tunnel", "auto_start", "false"),
)
EMPTY = ('<?xml version="1.0" encoding="UTF-8"?>\n<oor:items xmlns:oor="http://openoffice.org/2001/registry" '
         'xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\n'
         '</oor:items>\n')


def item(node: str, prop: str, value: str) -> str:
    return (f'<item oor:path="{node}"><prop oor:name="{prop}" oor:op="fuse"><value>{escape(value)}</value></prop>'
            f'</item>\n')


def write(xcu: Path, port: int, token: str) -> None:
    text = xcu.read_text(encoding="utf-8") if xcu.exists() else EMPTY
    wanted = [*SETTINGS, ("/org.nelson.http.http/http", "port", str(port)),
              ("/org.nelson.http.http/http", "auth_token", token)]
    for node, prop, _ in wanted:      # drop earlier values of these, then add ours
        text = re.sub(rf'<item oor:path="{re.escape(node)}"><prop oor:name="{prop}"[^>]*>.*?</item>\n?', "", text,
                      flags=re.S)
    text = text.replace("</oor:items>", "".join(item(*w) for w in wanted) + "</oor:items>")
    xcu.parent.mkdir(parents=True, exist_ok=True)
    xcu.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    profile, port, token_file = Path(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3])
    write(profile / "user" / "registrymodifications.xcu", port, token_file.read_text().strip())
