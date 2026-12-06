"""CSV 格式校验、批量事务导入和会话绑定的预检令牌。"""

import csv
import io
import ipaddress
import re
import secrets
import threading
import time
from cmdb.domain.constants import FIELDS, TYPES, STATUSES
from cmdb.domain.errors import Problem
from cmdb.storage.connection import connect


def parse_csv(raw):
    """只接受约定字段和有限大小的 UTF-8 CSV；支持 BOM 和引号。"""
    if len(raw) > 1048576:
        raise Problem("文件超过 1 MB")
    try:
        content = raw.decode("utf-8-sig")
        reader = csv.reader(io.StringIO(content, newline=""), strict=True)
        header = next(reader)
        if (
            len(header) != len(FIELDS)
            or len(set(header)) != len(header)
            or set(header) != set(FIELDS)
        ):
            raise Problem("表头必须包含全部约定字段，且不能重复或包含未知字段")
        records = []
        for row in reader:
            if not row or all((not x.strip() for x in row)):
                continue
            if len(row) != len(header):
                raise Problem(f"第 {reader.line_num} 行的列数不正确")
            records.append(dict(zip(header, row)))
            if len(records) > 500:
                raise Problem("最多导入 500 条记录")
        if not records:
            raise Problem("文件中没有资产记录")
        return records
    except (UnicodeDecodeError, csv.Error, StopIteration) as exc:
        raise Problem("CSV 编码或格式无效") from exc


def validate(raw, db):
    """同时检查文件内部和数据库已有编号、IP 冲突。"""
    result, errors, tags, ips = ([], [], set(), set())
    for number, source in enumerate(parse_csv(raw), 1):
        a = {k: source[k].strip() for k in FIELDS}
        a["asset_tag"] = a["asset_tag"].upper()
        issues = []
        if not re.fullmatch("[A-Z0-9-]{1,32}", a["asset_tag"]):
            issues.append("资产编号格式不正确")
        if not 1 <= len(a["name"]) <= 80:
            issues.append("名称须为 1～80 字符")
        if a["asset_type"] not in TYPES:
            issues.append("设备类型无效")
        if (
            not re.fullmatch("[0-9]+", a["u_height"])
            or not 1 <= int(a["u_height"]) <= 42
        ):
            issues.append("高度须为 1～42 的整数")
        if a["status"] not in STATUSES:
            issues.append("导入状态无效")
        if len(a["owner"]) > 80 or len(a["notes"]) > 500:
            issues.append("负责人或备注过长")
        if (
            a["asset_tag"] in tags
            or db.execute(
                "SELECT 1 FROM assets WHERE asset_tag=?", (a["asset_tag"],)
            ).fetchone()
        ):
            issues.append("资产编号重复")
        tags.add(a["asset_tag"])
        if a["management_ip"]:
            try:
                a["management_ip"] = str(ipaddress.IPv4Address(a["management_ip"]))
                if (
                    a["management_ip"] in ips
                    or db.execute(
                        "SELECT 1 FROM assets WHERE management_ip=?",
                        (a["management_ip"],),
                    ).fetchone()
                ):
                    issues.append("管理 IP 重复")
                ips.add(a["management_ip"])
            except ValueError:
                issues.append("管理 IP 必须为 IPv4")
        if issues:
            errors.append({"record": number, "errors": issues})
        result.append(a)
    return (result, errors)


def import_assets(raw, commit, path):
    """预检只读；提交重新校验并在单个事务内全部写入。"""
    db = connect(path)
    try:
        if commit:
            db.execute("BEGIN IMMEDIATE")
        records, errors = validate(raw, db)
        if commit and (not errors):
            for a in records:
                db.execute(
                    "INSERT INTO assets(asset_tag,name,asset_type,u_height,management_ip,status,owner,notes) VALUES(?,?,?,?,?,?,?,?)",
                    (
                        a["asset_tag"],
                        a["name"],
                        a["asset_type"],
                        int(a["u_height"]),
                        a["management_ip"] or None,
                        a["status"],
                        a["owner"],
                        a["notes"],
                    ),
                )
            db.commit()
        elif commit:
            db.rollback()
        return {
            "total": len(records),
            "errors": errors,
            "committed": bool(commit and (not errors)),
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


class ImportPreviews:

    def __init__(self):
        self.items = {}
        self.lock = threading.Lock()

    def preview(self, raw, owner, path):
        """保存成功预检的原始字节，将令牌绑定到当前会话。"""
        result = import_assets(raw, False, path)
        if result["errors"]:
            return result
        with self.lock:
            now = time.monotonic()
            self.items = {
                k: v for k, v in self.items.items() if now - v["created"] < 600
            }
            if len(self.items) >= 100:
                raise Problem("待确认的导入过多，请稍后重试")
            token = secrets.token_urlsafe(24)
            self.items[token] = {
                "owner": owner,
                "raw": raw,
                "created": now,
                "result": None,
            }
        result["token"] = token
        return result

    def commit(self, token, owner, path):
        """令牌十分钟有效；首次成功后缓存结果，重放不重复写入。"""
        with self.lock:
            item = self.items.get(token) if isinstance(token, str) else None
            if (
                not item
                or item["owner"] != owner
                or time.monotonic() - item["created"] >= 600
            ):
                raise Problem("导入预检已失效，请重新预检")
            if item["result"] is None:
                result = import_assets(item["raw"], True, path)
                if result["committed"]:
                    item["result"] = result
                return result
            return item["result"]
