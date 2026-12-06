"""设备连接和依赖关系，校验端点、重复与自身关联。"""

import sqlite3
from contextlib import closing
from cmdb.storage.connection import connect


def list_relations(path):
    """返回关系及两端资产的展示信息。"""
    with closing(connect(path)) as db:
        return [
            dict(r)
            for r in db.execute(
                """SELECT r.id,r.source_asset_id,r.target_asset_id,r.relation_type,
          s.asset_tag AS source_tag,s.name AS source_name,t.asset_tag AS target_tag,t.name AS target_name
          FROM asset_relations r JOIN assets s ON s.id=r.source_asset_id JOIN assets t ON t.id=r.target_asset_id
          ORDER BY s.asset_tag,t.asset_tag,r.relation_type"""
            )
        ]


def add(path, data):
    """禁止自身关联和重复关系，并确认两个端点均存在。"""
    source = data.get("source_asset_id")
    target = data.get("target_asset_id")
    kind = data.get("relation_type")
    if type(source) is not int or type(target) is not int:
        raise ValueError("请选择两台设备")
    if source == target:
        raise ValueError("不能关联自身")
    if kind not in ("connects_to", "depends_on"):
        raise ValueError("关系类型无效")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if (
            db.execute(
                "SELECT COUNT(*) FROM assets WHERE id IN (?,?)", (source, target)
            ).fetchone()[0]
            != 2
        ):
            raise ValueError("设备不存在")
        try:
            return db.execute(
                "INSERT INTO asset_relations(source_asset_id,target_asset_id,relation_type) VALUES(?,?,?)",
                (source, target, kind),
            ).lastrowid
        except sqlite3.IntegrityError as exc:
            raise ValueError("关系已存在") from exc


def delete(path, rid):
    """删除指定关系；对象不存在时返回业务错误。"""
    if type(rid) is not int:
        raise ValueError("请选择关系")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("DELETE FROM asset_relations WHERE id=?", (rid,)).rowcount:
            raise ValueError("关系不存在")
