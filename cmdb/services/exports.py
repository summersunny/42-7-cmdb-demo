"""从同一数据库快照生成 CSV，并防止公式单元格注入。"""

import csv
import io
from contextlib import closing
from cmdb.storage.connection import connect

QUERIES = {
    "assets": """SELECT a.asset_tag,a.name,a.asset_type,a.u_height,a.management_ip,a.status,a.owner,a.notes,
       rooms.code AS room_code,r.code AS rack_code,p.start_u,CASE WHEN p.start_u IS NULL THEN NULL ELSE p.start_u+a.u_height-1 END AS end_u
       FROM assets a LEFT JOIN placements p ON p.asset_id=a.id LEFT JOIN racks r ON r.id=p.rack_id LEFT JOIN rooms ON rooms.id=r.room_id ORDER BY a.asset_tag""",
    "racks": """SELECT rooms.code AS room_code,rooms.name AS room_name,r.code AS rack_code,42 AS capacity_u,
       COALESCE(SUM(a.u_height),0) AS used_u,42-COALESCE(SUM(a.u_height),0) AS free_u,
       ROUND(100.0*COALESCE(SUM(a.u_height),0)/42,2) AS utilization_percent
       FROM racks r LEFT JOIN rooms ON rooms.id=r.room_id LEFT JOIN placements p ON p.rack_id=r.id LEFT JOIN assets a ON a.id=p.asset_id
       GROUP BY r.id ORDER BY rooms.code,r.code""",
    "relations": """SELECT s.asset_tag AS source_tag,s.name AS source_name,r.relation_type,t.asset_tag AS target_tag,t.name AS target_name
       FROM asset_relations r JOIN assets s ON s.id=r.source_asset_id JOIN assets t ON t.id=r.target_asset_id ORDER BY s.asset_tag,t.asset_tag,r.relation_type""",
}


def safe_cell(value):
    """为潜在公式文本加单引号，防止表格软件执行。"""
    if value is None:
        return ""
    if isinstance(value, str) and value.lstrip(" \t\r\n").startswith(
        ("=", "+", "-", "@")
    ):
        return "'" + value
    if isinstance(value, str) and value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def export_csv(path, kind):
    """读取一个一致快照并生成带 UTF-8 BOM 的 CSV。"""
    if kind not in QUERIES:
        raise ValueError("未知导出类型")
    with closing(connect(path)) as db:
        db.execute("BEGIN")
        cursor = db.execute(QUERIES[kind])
        headers = [x[0] for x in cursor.description]
        rows = cursor.fetchall()
        db.commit()
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(headers)
    for row in rows:
        writer.writerow([safe_cell(v) for v in row])
    return output.getvalue().encode("utf-8-sig")
