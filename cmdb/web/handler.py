"""HTTP 传输：同源校验、请求大小、静态白名单和统一错误响应。"""

import json
import sqlite3
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit
from cmdb.domain.errors import Conflict, Problem
from cmdb.web.api import ApiRoutes

MAX_BODY_BYTES = 1024 * 1024


class Handler(ApiRoutes, BaseHTTPRequestHandler):
    @property
    def app(self):
        return self.server.application

    def respond(
        self, status, body, kind="application/json; charset=utf-8", cookie=None
    ):
        data = (
            body
            if isinstance(body, bytes)
            else json.dumps(body, ensure_ascii=False).encode("utf-8")
        )
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(data)

    def safe_host(self):
        """只接受配置允许的访问主机和当前监听端口。"""
        authority = self.headers.get("Host", "")
        try:
            url = urlsplit("//" + authority)
            port = url.port if url.port is not None else 80
            return (
                url.hostname in self.app.settings.allowed_hosts
                and port == self.server.server_port
                and not url.username
                and not url.password
                and not url.path
                and not url.query
                and not url.fragment
            )
        except ValueError:
            return False

    def do_GET(self):
        if not self.safe_host():
            return self.respond(403, {"error": "无效的主机"})
        # 路径来自固定白名单，不把用户输入直接拼接到文件系统路径。
        static = self.server.static_routes.get(self.path)
        try:
            if static:
                relative, kind = static
                return self.respond(
                    200, (self.app.settings.static_dir / relative).read_bytes(), kind
                )
            return self.get_api()
        except sqlite3.Error:
            return self.respond(500, {"error": "数据读取失败，请重试"})

    def do_POST(self):
        origin = "http://" + self.headers.get("Host", "")
        if not self.safe_host() or self.headers.get("Origin") != origin:
            return self.respond(403, {"error": "请求来源无效"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY_BYTES:
                raise Problem("请求大小无效")
            raw = self.rfile.read(length)
            if self.path != "/api/import/preview" and not isinstance(
                json.loads(raw), dict
            ):
                raise Problem("JSON 请求体须为对象")
            return self.post_api(raw)
        except Conflict as exc:
            return self.respond(409, {"error": str(exc)})
        except (Problem, ValueError, UnicodeDecodeError) as exc:
            return self.respond(400, {"error": str(exc)})
        except sqlite3.Error:
            return self.respond(500, {"error": "数据保存失败，请重试"})
