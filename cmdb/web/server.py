"""HTTP 服务器工厂；静态文件路由明确列出，应用状态不共享。"""

from http.server import HTTPServer
from cmdb.application import Application
from cmdb.web.handler import Handler

STATIC_ROUTES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/static/app.css": ("css/app.css", "text/css; charset=utf-8"),
}
# 按 index.html 的顺序加载，共享同一个页面状态。
SCRIPT_NAMES = (
    "state",
    "common",
    "inventory",
    "board",
    "assets",
    "rooms",
    "imports",
    "placement",
    "relations",
    "session",
)
for name in SCRIPT_NAMES:
    STATIC_ROUTES[f"/static/js/{name}.js"] = (
        f"js/{name}.js",
        "text/javascript; charset=utf-8",
    )


def create_server(settings):
    """绑定配置中的 IPv4 地址和端口；调用方负责 server_close。"""
    server = HTTPServer((settings.host, settings.port), Handler)
    server.application = Application(settings)
    server.static_routes = STATIC_ROUTES
    return server
