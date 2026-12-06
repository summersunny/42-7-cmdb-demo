"""机柜编号、删除保护及机房归属规则。"""

import re
import sqlite3
from contextlib import closing
from cmdb.storage.connection import connect
from cmdb.domain.errors import Problem


def change_rack(action, code="", rack_id=None, *, path):
    """新增、重命名或删除空机柜；至少保留一个机柜。"""
    if action in ("create", "rename"):
        if not isinstance(code, str) or not re.fullmatch(
            "[A-Za-z0-9-]{1,32}", code.strip()
        ):
            raise Problem("机柜编号须为 1～32 位字母、数字或连字符")
        code = code.strip().upper()
    if action in ("rename", "delete") and type(rack_id) is not int:
        raise Problem("请选择机柜")
    db = connect(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        if action == "create":
            rack_id = db.execute(
                "INSERT INTO racks(code,room_id) VALUES(?,(SELECT id FROM rooms ORDER BY id LIMIT 1))",
                (code,),
            ).lastrowid
        elif action == "rename":
            if not db.execute(
                "UPDATE racks SET code=? WHERE id=?", (code, rack_id)
            ).rowcount:
                raise Problem("机柜不存在，请刷新")
        elif action == "delete":
            if not db.execute("SELECT 1 FROM racks WHERE id=?", (rack_id,)).fetchone():
                raise Problem("机柜不存在，请刷新")
            if db.execute(
                "SELECT 1 FROM placements WHERE rack_id=?", (rack_id,)
            ).fetchone():
                raise Problem("机柜中还有设备，请先移动设备")
            if db.execute("SELECT count(*) FROM racks").fetchone()[0] <= 1:
                raise Problem("请至少保留一个机柜")
            db.execute("DELETE FROM racks WHERE id=?", (rack_id,))
        else:
            raise Problem("操作无效")
        db.commit()
        return rack_id
    except sqlite3.IntegrityError as exc:
        db.rollback()
        raise Problem("机柜编号已存在") from exc
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def rack_room(path, rid, room_id):
    """校验机房存在后修改机柜归属。"""
    if type(rid) is not int or type(room_id) is not int:
        raise ValueError("请选择机柜和机房")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM rooms WHERE id=?", (room_id,)).fetchone():
            raise ValueError("机房不存在")
        if not db.execute(
            "UPDATE racks SET room_id=? WHERE id=?", (room_id, rid)
        ).rowcount:
            raise ValueError("机柜不存在")
