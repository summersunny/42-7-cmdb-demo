"""基于一致快照计算资产数量、占用率及空闲 U 区间。"""

from contextlib import closing
from cmdb.storage.connection import connect


def stats(path):
    """统计所有已上架设备，包括维修设备；按机柜扫描连续空闲区间。"""
    with closing(connect(path)) as db:
        db.execute("BEGIN")
        assets = db.execute(
            "SELECT status,COUNT(*) AS n FROM assets GROUP BY status"
        ).fetchall()
        rackrows = db.execute(
            "SELECT id,code,version FROM racks ORDER BY code"
        ).fetchall()
        positions = db.execute(
            "SELECT p.rack_id,p.start_u,a.u_height FROM placements p JOIN assets a ON a.id=p.asset_id"
        ).fetchall()
        db.commit()
    counts = {k: 0 for k in ("in_stock", "in_service", "maintenance", "retired")}
    counts.update({x["status"]: x["n"] for x in assets})
    results = []
    for r in rackrows:
        used = set()
        for p in positions:
            if p["rack_id"] == r["id"]:
                used.update(range(p["start_u"], p["start_u"] + p["u_height"]))
        gaps = []
        start = None
        for u in range(1, 44):
            if u <= 42 and u not in used:
                if start is None:
                    start = u
            elif start is not None:
                gaps.append({"start_u": start, "end_u": u - 1})
                start = None
        results.append(
            {
                "id": r["id"],
                "code": r["code"],
                "version": r["version"],
                "used_u": len(used),
                "free_u": 42 - len(used),
                "utilization_percent": round(len(used) * 100 / 42, 2),
                "free_ranges": gaps,
            }
        )
    total = sum((x["used_u"] for x in results))
    capacity = 42 * len(results)
    return {
        "asset_count": sum(counts.values()),
        "rack_count": len(results),
        "used_u": total,
        "capacity_u": capacity,
        "utilization_percent": round(total * 100 / capacity, 2) if capacity else None,
        "status_counts": counts,
        "racks": results,
    }
