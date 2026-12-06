"""无副作用的资产与机柜列表查询。"""

from contextlib import closing
from cmdb.storage.connection import connect


def snapshot(path):
    with closing(connect(path)) as db:
        rows = db.execute(
            "SELECT a.*,p.start_u,p.rack_id,r.code AS rack_code FROM assets a LEFT JOIN placements p ON p.asset_id=a.id LEFT JOIN racks r ON r.id=p.rack_id ORDER BY a.asset_tag"
        ).fetchall()
        return [dict(r) for r in rows]


def racks(path):
    with closing(connect(path)) as db:
        return [
            dict(r)
            for r in db.execute(
                "SELECT r.id,r.code,r.version,r.room_id,rooms.code AS room_code,rooms.name AS room_name FROM racks r LEFT JOIN rooms ON rooms.id=r.room_id ORDER BY r.code"
            )
        ]
