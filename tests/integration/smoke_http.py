"""Launch a disposable database and verify the real HTTP contract."""

import argparse
import http.cookiejar
import json
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default=str(Path(__file__).resolve().parents[2]))
    args = parser.parse_args()
    project = Path(args.project).resolve()
    with tempfile.TemporaryDirectory() as temporary:
        database = Path(temporary) / "smoke.sqlite3"
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        config = Path(temporary) / "settings.toml"
        config.write_text(
            f'[server]\nhost = "127.0.0.1"\nport = {port}\nallowed_hosts = ["127.0.0.1", "localhost"]\n[database]\npath = "{database.as_posix()}"\n',
            encoding="utf-8",
        )
        log = open(Path(temporary) / "server.log", "w", encoding="utf-8")
        proc = subprocess.Popen(
            [
                sys.executable,
                "-B",
                "-X",
                "utf8",
                str(project / "app.py"),
                "--config",
                str(config),
            ],
            cwd=temporary,
            stdout=log,
            stderr=log,
        )
        jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(jar)
        )
        csrf = ""

        def request(path, data=None, raw=None, extra_headers=None):
            payload = (
                raw
                if raw is not None
                else json.dumps(data).encode() if data is not None else None
            )
            req = urllib.request.Request(
                base + path,
                data=payload,
                headers={
                    "Origin": base,
                    "Content-Type": (
                        "text/csv" if raw is not None else "application/json"
                    ),
                    "X-CSRF-Token": csrf,
                },
            )
            for key, value in (extra_headers or {}).items():
                req.add_header(key, value)
            try:
                with opener.open(req, timeout=3) as response:
                    return (response.status, response.read())
            except urllib.error.HTTPError as error:
                return (error.code, error.read())

        def decoded(path, data=None):
            code, body = request(path, data)
            assert code == 200, (path, code, body)
            return json.loads(body)

        try:
            startup_error = None
            for attempt in range(100):
                if proc.poll() is not None:
                    raise RuntimeError("server exited before ready")
                try:
                    if request("/api/health")[0] == 200:
                        break
                except OSError as exc:
                    startup_error = exc
                    time.sleep(0.1)
            else:
                raise RuntimeError(f"server startup timed out: {startup_error}")
            code, page = request("/")
            assert code == 200
            scripts = re.findall(r'<script[^>]*src="([^"]+)"', page.decode("utf-8"))
            assert len(scripts) == 10 and scripts[-1] == "/static/js/session.js"
            for script in scripts:
                assert request(script)[0] == 200, script
            assert request("/static/app.css")[0] == 200
            assert request("/static/../app.py")[0] != 200
            assert (
                request(
                    "/api/health", extra_headers={"Host": f"attacker.example:{port}"}
                )[0]
                == 403
            )
            assert (
                request(
                    "/api/session/login",
                    {},
                    extra_headers={"Origin": "http://attacker.example"},
                )[0]
                == 403
            )
            assert request("/api/session/login", raw=b"[]")[0] == 400
            assert request("/api/assets")[0] == 401
            account = decoded(
                "/api/session/login", {"username": "editor", "password": "cmdb-editor"}
            )
            csrf = account["csrf_token"]
            assert (
                request(
                    "/api/rooms",
                    {"action": "create"},
                    extra_headers={"X-CSRF-Token": "wrong"},
                )[0]
                == 403
            )
            assets = decoded("/api/assets")
            racks = decoded("/api/racks")
            assert len(decoded("/api/rooms")) == 1
            assert decoded("/api/relations") == []
            assert decoded("/api/stats")["asset_count"] == 0
            assert len(assets) == 0 and len(racks) == 1
            decoded(
                "/api/assets/manage",
                {
                    "action": "create",
                    "asset_tag": "HTTP-ASSET",
                    "name": "Smoke asset",
                    "asset_type": "server",
                    "u_height": 2,
                    "management_ip": "",
                    "status": "in_stock",
                    "owner": "",
                    "notes": "",
                },
            )
            asset = decoded("/api/assets")[0]
            rack = next((r for r in racks if r["code"] == "R-A01"))
            payload = {
                "asset_id": asset["id"],
                "rack_id": rack["id"],
                "start_u": 30,
                "asset_version": asset["version"],
                "rack_versions": {str(rack["id"]): rack["version"]},
            }
            decoded("/api/place", payload)
            assert request("/api/place", payload)[0] == 409
            assets = decoded("/api/assets")
            racks = decoded("/api/racks")
            a = next((a for a in assets if a["id"] == asset["id"]))
            r = next((r for r in racks if r["id"] == rack["id"]))
            decoded(
                "/api/unplace",
                {
                    "asset_id": a["id"],
                    "asset_version": a["version"],
                    "rack_versions": {str(r["id"]): r["version"]},
                },
            )
            csv = b"asset_tag,name,asset_type,u_height,management_ip,status,owner,notes\nHTTP-NEW,Smoke,server,1,,in_stock,,\n"
            code, body = request("/api/import/preview", raw=csv)
            assert code == 200, (code, body)
            preview = json.loads(body)
            assert not preview["errors"] and preview["token"]
            first = decoded("/api/import/commit", {"token": preview["token"]})
            second = decoded("/api/import/commit", {"token": preview["token"]})
            assert first["committed"] and second["committed"]
            assert len(decoded("/api/assets")) == 2
            for endpoint in ("assets", "racks", "relations"):
                code, body = request(f"/api/exports/{endpoint}.csv")
                assert code == 200 and body.startswith(b"\xef\xbb\xbf")
            assert request(f"/api/racks/{rack['id']}/export.svg")[0] == 200
            decoded("/api/session/logout", {})
            account = decoded(
                "/api/session/login", {"username": "viewer", "password": "cmdb-viewer"}
            )
            csrf = account["csrf_token"]
            assert request("/api/unplace", {"asset_id": -1})[0] == 403
            assert request("/api/assets")[0] == 200
            print(
                "HTTP smoke passed: startup, static files, login, permissions, stale versions, import replay, CSV and SVG"
            )
        except Exception:
            log.flush()
            print(
                (Path(temporary) / "server.log").read_text(
                    encoding="utf-8", errors="replace"
                ),
                file=sys.stderr,
            )
            raise
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            log.close()


if __name__ == "__main__":
    main()
