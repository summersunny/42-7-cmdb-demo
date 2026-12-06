"""查询机柜快照并使用 XML 库生成安全的 SVG。"""

from contextlib import closing
import xml.etree.ElementTree as ET
from cmdb.domain.errors import Problem
from cmdb.storage.connection import connect


def rack_svg(rack_id, path):
    """先读取机柜快照，再通过 XML 库自动转义资产文本。"""
    if type(rack_id) is not int:
        raise Problem("请选择机柜")
    with closing(connect(path)) as db:
        db.execute("BEGIN")
        rack = db.execute("SELECT code FROM racks WHERE id=?", (rack_id,)).fetchone()
        if not rack:
            raise Problem("机柜不存在")
        items = [
            dict(x)
            for x in db.execute(
                "SELECT a.asset_tag,a.name,a.u_height,p.start_u FROM placements p JOIN assets a ON a.id=p.asset_id WHERE p.rack_id=?",
                (rack_id,),
            )
        ]
        db.commit()
    ns = "http://www.w3.org/2000/svg"
    ET.register_namespace("", ns)
    root = ET.Element(
        f"{{{ns}}}svg",
        {"viewBox": "0 0 500 1130", "width": "500", "height": "1130", "role": "img"},
    )

    def node(tag, attrs, text=None):
        el = ET.SubElement(root, f"{{{ns}}}{tag}", attrs)
        if text is not None:
            el.text = str(text)

    node("rect", {"width": "500", "height": "1130", "fill": "white"})
    node(
        "text",
        {"x": "24", "y": "32", "font-size": "20", "font-family": "sans-serif"},
        "机柜 " + rack["code"],
    )
    used = sum((a["u_height"] for a in items))
    node(
        "text",
        {"x": "24", "y": "55", "font-size": "13", "font-family": "sans-serif"},
        f"已用 {used}U / 42U · 空闲 {42 - used}U · 利用率 {used / 42:.2%}",
    )
    for u in range(42, 0, -1):
        y = 70 + (42 - u) * 24
        node(
            "rect",
            {
                "x": "55",
                "y": str(y),
                "width": "420",
                "height": "24",
                "fill": "#f2f6f5",
                "stroke": "#b8c9c8",
            },
        )
        node(
            "text",
            {
                "x": "12",
                "y": str(y + 16),
                "font-size": "12",
                "font-family": "sans-serif",
            },
            f"U{u:02}",
        )
    for a in items:
        end = a["start_u"] + a["u_height"] - 1
        y = 70 + (42 - end) * 24
        node(
            "rect",
            {
                "x": "57",
                "y": str(y + 1),
                "width": "416",
                "height": str(a["u_height"] * 24 - 2),
                "fill": "#c2e9df",
                "stroke": "#389b88",
            },
        )
        node(
            "text",
            {
                "x": "64",
                "y": str(y + 16),
                "font-size": "12",
                "font-family": "sans-serif",
            },
            f"{a['asset_tag']} · {a['name']} (U{a['start_u']}–U{end})",
        )
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
