import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cmdb.domain.constants import FIELDS
from cmdb.domain.errors import Problem
from cmdb.storage.schema import init
from cmdb.storage.queries import racks, snapshot
from cmdb.services.racks import change_rack
from cmdb.services.imports import import_assets
from cmdb.services.placement import place, unplace
from cmdb.rendering.rack import rack_svg

HEADER = ",".join(FIELDS) + "\n"


def row(tag, height, status="in_stock"):
    return f"{tag},测试设备,server,{height},,{status},,\n"


class Rules(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "test.sqlite3"
        init(self.db)

    def tearDown(self):
        self.tmp.cleanup()

    def load(self, text):
        return import_assets((HEADER + text).encode(), True, self.db)

    def test_interval_and_boundaries(self):
        self.load(row("A", 4) + row("B", 4) + row("C", 2))
        place(1, 10, self.db)
        with self.assertRaises(Problem):
            place(2, 11, self.db)
        place(2, 14, self.db)
        place(3, 41, self.db)
        with self.assertRaises(Problem):
            place(3, 42, self.db)
        self.assertEqual(snapshot(self.db)[2]["start_u"], 41)
        place(2, 14, self.db)

    def test_import_is_atomic_and_rechecks(self):
        self.load(row("EXISTS", 1))
        raw = (HEADER + row("NEW", 2) + row("EXISTS", 1)).encode()
        self.assertTrue(import_assets(raw, False, self.db)["errors"])
        self.assertFalse(import_assets(raw, True, self.db)["committed"])
        self.assertEqual(len(snapshot(self.db)), 1)

    def test_retired_and_invalid_input(self):
        self.load(row("OLD", 1, "retired"))
        with self.assertRaises(Problem):
            place(1, 1, self.db)
        self.assertTrue(
            import_assets((HEADER + row("BAD", 43)).encode(), False, self.db)["errors"]
        )

    def test_csv_quoted_and_bom(self):
        raw = ("\ufeff" + HEADER + 'A,"名称,中文",switch,1,,in_stock,,\n').encode()
        self.assertTrue(import_assets(raw, True, self.db)["committed"])
        self.assertEqual(snapshot(self.db)[0]["name"], "名称,中文")

    def test_multiple_racks_and_atomic_move(self):
        self.load(row("A", 2) + row("B", 2))
        second = change_rack("create", "r-a02", path=self.db)
        place(1, 10, self.db, 1)
        place(2, 10, self.db, second)
        with self.assertRaises(Problem):
            place(1, 10, self.db, second)
        self.assertEqual(snapshot(self.db)[0]["rack_id"], 1)
        place(1, 12, self.db, second)
        self.assertEqual(snapshot(self.db)[0]["rack_id"], second)
        with self.assertRaises(Problem):
            change_rack("delete", rack_id=second, path=self.db)
        change_rack("rename", "new-02", second, path=self.db)
        self.assertEqual(snapshot(self.db)[0]["rack_code"], "NEW-02")
        with self.assertRaises(Problem):
            change_rack("create", "new-02", path=self.db)
        change_rack("delete", rack_id=1, path=self.db)
        init(self.db)
        self.assertEqual(len(racks(self.db)), 1)
        with self.assertRaises(Problem):
            change_rack("delete", rack_id=second, path=self.db)

    def test_unplace_and_svg_escape(self):
        self.load('A,"服务器 <一>",server,2,,in_stock,,\n' + row("B", 1, "maintenance"))
        place(1, 41, self.db)
        place(2, 1, self.db)
        svg = rack_svg(1, self.db).decode("utf-8")
        self.assertIn("服务器 &lt;一&gt;", svg)
        self.assertIn("U41–U42", svg)
        unplace(1, self.db)
        unplace(2, self.db)
        assets = snapshot(self.db)
        self.assertEqual([a["status"] for a in assets], ["in_stock", "maintenance"])
        self.assertIsNone(assets[0]["rack_id"])
        with self.assertRaises(Problem):
            unplace(1, self.db)


if __name__ == "__main__":
    unittest.main()
