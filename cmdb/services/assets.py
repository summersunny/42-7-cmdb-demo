"""资产字段校验、状态约束与事务保存。"""

import re
import ipaddress
import sqlite3
from contextlib import closing
from cmdb.storage.connection import connect
from cmdb.domain.errors import Conflict


def asset_change(path, data):
    """在写事务中检查版本、字段和位置状态，再保存或删除资产。"""
    action = data.get("action")
    aid = data.get("id")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        old = (
            db.execute(
                "SELECT a.*,p.rack_id FROM assets a LEFT JOIN placements p ON p.asset_id=a.id WHERE a.id=?",
                (aid,),
            ).fetchone()
            if type(aid) is int
            else None
        )
        if (
            action in ("edit", "delete")
            and old
            and ("version" in data)
            and (type(data["version"]) is not int or data["version"] != old["version"])
        ):
            raise Conflict("资产已变化，请刷新后重试")
        if action == "delete":
            if not old:
                raise ValueError("资产不存在")
            if old["rack_id"] is not None:
                raise ValueError("请先下架设备")
            if db.execute(
                "SELECT 1 FROM asset_relations WHERE source_asset_id=? OR target_asset_id=?",
                (aid, aid),
            ).fetchone():
                raise ValueError("资产存在设备关系，请先解除")
            db.execute("DELETE FROM assets WHERE id=?", (aid,))
            return aid
        if action not in ("create", "edit"):
            raise ValueError("无效操作")
        if action == "edit" and (not old):
            raise ValueError("资产不存在")
        fields = (
            "asset_tag",
            "name",
            "asset_type",
            "u_height",
            "management_ip",
            "status",
            "owner",
            "notes",
        )
        v = {k: data.get(k, "") for k in fields}
        for k in fields:
            if k != "u_height" and (not isinstance(v[k], str)):
                raise ValueError("字段类型无效")
            if isinstance(v[k], str):
                v[k] = v[k].strip()
        v["asset_tag"] = v["asset_tag"].upper()
        if not re.fullmatch("[A-Z0-9-]{1,32}", v["asset_tag"]):
            raise ValueError("资产编号格式无效")
        if old and v["asset_tag"] != old["asset_tag"]:
            raise ValueError("资产编号不可修改")
        if (
            not 1 <= len(v["name"]) <= 80
            or len(v["owner"]) > 80
            or len(v["notes"]) > 500
        ):
            raise ValueError("名称、负责人或备注长度无效")
        if v["asset_type"] not in ("server", "switch", "storage", "other"):
            raise ValueError("类型无效")
        if type(v["u_height"]) is not int or not 1 <= v["u_height"] <= 42:
            raise ValueError("高度必须为 1～42 整数")
        if old and old["rack_id"] is not None and (v["u_height"] != old["u_height"]):
            raise ValueError("已上架设备请先下架再修改高度")
        if v["status"] not in ("in_stock", "maintenance", "retired", "in_service"):
            raise ValueError("状态无效")
        placed = bool(old and old["rack_id"] is not None)
        if (
            placed
            and v["status"] in ("in_stock", "retired")
            or (not placed and v["status"] == "in_service")
        ):
            raise ValueError("资产状态与上架位置不一致")
        if v["management_ip"]:
            try:
                v["management_ip"] = str(ipaddress.IPv4Address(v["management_ip"]))
            except ValueError:
                raise ValueError("管理 IP 必须为 IPv4")
        else:
            v["management_ip"] = None
        values = tuple((v[k] for k in fields))
        try:
            if action == "create":
                return db.execute(
                    "INSERT INTO assets(asset_tag,name,asset_type,u_height,management_ip,status,owner,notes) VALUES(?,?,?,?,?,?,?,?)",
                    values,
                ).lastrowid
            db.execute(
                "UPDATE assets SET asset_tag=?,name=?,asset_type=?,u_height=?,management_ip=?,status=?,owner=?,notes=? WHERE id=?",
                values + (aid,),
            )
            return aid
        except sqlite3.IntegrityError as exc:
            raise ValueError("资产编号或管理 IP 已存在") from exc
