"""密码校验、CSRF 与内存会话；每个应用实例维护独立会话。"""

from cmdb.security.passwords import derive_password
import hmac
import secrets
import threading
import time
from http.cookies import SimpleCookie, CookieError

COOKIE = "cmdb_session"
IDLE_SECONDS = 3600


def cookie_value(header):
    try:
        cookie = SimpleCookie()
        cookie.load(header or "")
        return cookie[COOKIE].value if COOKIE in cookie else None
    except CookieError:
        return None


def set_cookie(token):
    return f"{COOKIE}={token}; Path=/; HttpOnly; SameSite=Strict"


def clear_cookie():
    return f"{COOKIE}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"


class Sessions:
    """Methods return (HTTP status, JSON body[, Set-Cookie header])."""

    def __init__(self, clock=time.monotonic):
        self._sessions = {}
        self._clock = clock
        self._lock = threading.Lock()

    def login(self, db, username, password):
        """校验密码后生成随机会话与 CSRF 令牌。"""
        if (
            not isinstance(username, str)
            or not isinstance(password, str)
            or len(username) > 128
            or (len(password) > 1024)
        ):
            return (401, {"error": "用户名或密码错误"}, None)
        row = db.execute(
            "SELECT salt,password_hash,role,is_active FROM users WHERE username=?",
            (username,),
        ).fetchone()
        salt = row[0] if row else b"\x00" * 16
        digest = derive_password(password, salt)
        if not row or not hmac.compare_digest(digest, row[1]) or (not row[3]):
            return (401, {"error": "用户名或密码错误"}, None)
        token, csrf = (secrets.token_urlsafe(32), secrets.token_urlsafe(32))
        with self._lock:
            now = self._clock()
            self._sessions = {
                k: v
                for k, v in self._sessions.items()
                if now - v["seen"] < IDLE_SECONDS
            }
            self._sessions[token] = {
                "username": username,
                "role": row[2],
                "csrf": csrf,
                "seen": now,
            }
        return (
            200,
            {"username": username, "role": row[2], "csrf_token": csrf},
            set_cookie(token),
        )

    def current(self, cookie_header, csrf=None, write=False, editor=False):
        """检查空闲超时、CSRF 和角色；有效访问延长空闲期限。"""
        token = cookie_value(cookie_header)
        with self._lock:
            item = self._sessions.get(token)
            if not item or self._clock() - item["seen"] >= IDLE_SECONDS:
                if token:
                    self._sessions.pop(token, None)
                return (401, {"error": "请先登录或重新登录"})
            if write and (
                not isinstance(csrf, str) or not hmac.compare_digest(item["csrf"], csrf)
            ):
                return (403, {"error": "请求校验失败，请刷新页面后重试"})
            if editor and item["role"] != "editor":
                return (403, {"error": "当前账号没有修改权限"})
            item["seen"] = self._clock()
            return (
                200,
                {
                    "username": item["username"],
                    "role": item["role"],
                    "csrf_token": item["csrf"],
                },
            )

    def logout(self, cookie_header, csrf):
        """CSRF 校验成功后删除服务端会话。"""
        status, body = self.current(cookie_header, csrf=csrf, write=True)
        if status != 200:
            return (status, body, None)
        with self._lock:
            self._sessions.pop(cookie_value(cookie_header), None)
        return (200, {"ok": True}, clear_cookie())
