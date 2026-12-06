"""统一创建 SQLite 连接；调用方负责关闭及事务边界。"""

import sqlite3


def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db
