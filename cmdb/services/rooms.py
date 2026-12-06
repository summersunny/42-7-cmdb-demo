"""机房维护与删除保护。"""

import re
import sqlite3
from contextlib import closing
from cmdb.storage.connection import connect


def rooms(path):
    """按编号返回机房列表。"""
    with closing(connect(path)) as db:
        return [dict(x) for x in db.execute("SELECT * FROM rooms ORDER BY code")]


def room_change(path, data):
    """维护机房；含机柜或仅剩一个机房时禁止删除。"""
    action = data.get("action")
    rid = data.get("id")
    code = data.get("code", "")
    name = data.get("name", "")
    if action in ("create", "edit"):
        if not isinstance(code, str) or not re.fullmatch(
            "[A-Za-z0-9-]{1,32}", code.strip()
        ):
            raise ValueError("机房编号须为字母、数字或连字符")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
            raise ValueError("机房名称须为 1～80 字符")
        code = code.strip().upper()
        name = name.strip()
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        try:
            if action == "create":
                return db.execute(
                    "INSERT INTO rooms(code,name) VALUES(?,?)", (code, name)
                ).lastrowid
            if type(rid) is not int:
                raise ValueError("请选择机房")
            if action == "edit":
                if not db.execute(
                    "UPDATE rooms SET code=?,name=? WHERE id=?", (code, name, rid)
                ).rowcount:
                    raise ValueError("机房不存在")
                return rid
            if action == "delete":
                if db.execute("SELECT 1 FROM racks WHERE room_id=?", (rid,)).fetchone():
                    raise ValueError("机房中仍有机柜")
                if db.execute("SELECT count(*) FROM rooms").fetchone()[0] <= 1:
                    raise ValueError("请至少保留一个机房")
                if not db.execute("DELETE FROM rooms WHERE id=?", (rid,)).rowcount:
                    raise ValueError("机房不存在")
                return rid
            raise ValueError("无效操作")
        except sqlite3.IntegrityError as exc:
            raise ValueError("机房编号重复") from exc
