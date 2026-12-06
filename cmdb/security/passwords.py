"""账号初始化和登录共用的密码派生算法。"""

import hashlib

ITERATIONS = 240_000


def derive_password(password: str, salt: bytes) -> bytes:
    """PBKDF2 加盐派生；数据库不保存明文密码。"""
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
