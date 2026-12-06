"""设备上架、移动、下架及乐观并发检查。"""

from contextlib import closing
from cmdb.domain.errors import Problem, Conflict
from cmdb.storage.connection import connect


def check_versions(db, asset, asset_version, rack_versions, required):
    """比对客户端读取的资产及相关机柜版本，阻止旧请求覆盖新数据。"""
    if asset_version is None and rack_versions is None:
        return
    if (
        type(asset_version) is not int
        or asset["version"] != asset_version
        or (not isinstance(rack_versions, dict))
    ):
        raise Conflict("数据已变化，请刷新后重试")
    for rid in set(required):
        rack = db.execute("SELECT version FROM racks WHERE id=?", (rid,)).fetchone()
        if (
            not rack
            or type(rack_versions.get(str(rid))) is not int
            or rack_versions[str(rid)] != rack["version"]
        ):
            raise Conflict("机柜已变化，请刷新后重试")


def place(asset_id, start, path, rack_id=1, asset_version=None, rack_versions=None):
    """校验设备位置并保存上架关系，跨柜移动整笔提交。"""
    if type(asset_id) is not int or type(start) is not int or type(rack_id) is not int:
        raise Problem("资产、机柜和起始 U 必须有效")
    db = connect(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        a = db.execute("SELECT * FROM assets WHERE id=?", (asset_id,)).fetchone()
        if a is None:
            raise Problem("资产不存在")
        if not db.execute("SELECT 1 FROM racks WHERE id=?", (rack_id,)).fetchone():
            raise Problem("机柜不存在，请刷新")
        original = db.execute(
            "SELECT rack_id FROM placements WHERE asset_id=?", (asset_id,)
        ).fetchone()
        check_versions(
            db,
            a,
            asset_version,
            rack_versions,
            [rack_id] + ([original["rack_id"]] if original else []),
        )
        if a["status"] == "retired":
            raise Problem("退役资产不能上架")
        end = start + a["u_height"] - 1
        if start < 1 or end > 42:
            raise Problem("设备超出 U1～U42 范围")
        conflict = db.execute(
            """SELECT a.asset_tag FROM placements p JOIN assets a ON a.id=p.asset_id
          WHERE p.rack_id=? AND p.asset_id<>? AND ? BETWEEN p.start_u AND p.start_u+a.u_height-1""",
            (rack_id, asset_id, start),
        ).fetchone()
        if conflict:
            raise Problem(f"与 {conflict[0]} 的 U 位重叠")
        db.execute(
            "INSERT INTO placements(asset_id,rack_id,start_u) VALUES(?,?,?) ON CONFLICT(asset_id) DO UPDATE SET start_u=excluded.start_u,rack_id=excluded.rack_id",
            (asset_id, rack_id, start),
        )
        if a["status"] == "in_stock":
            db.execute("UPDATE assets SET status='in_service' WHERE id=?", (asset_id,))
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def unplace(asset_id, path, asset_version=None, rack_versions=None):
    """删除位置并把在用资产转回库存；维修状态保持不变。"""
    if type(asset_id) is not int:
        raise Problem("请选择设备")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        asset = db.execute("SELECT * FROM assets WHERE id=?", (asset_id,)).fetchone()
        if not asset:
            raise Problem("资产不存在")
        position = db.execute(
            "SELECT rack_id FROM placements WHERE asset_id=?", (asset_id,)
        ).fetchone()
        if position:
            check_versions(
                db, asset, asset_version, rack_versions, [position["rack_id"]]
            )
        if not db.execute(
            "DELETE FROM placements WHERE asset_id=?", (asset_id,)
        ).rowcount:
            raise Problem("设备尚未上架")
        if asset["status"] == "in_service":
            db.execute("UPDATE assets SET status='in_stock' WHERE id=?", (asset_id,))
