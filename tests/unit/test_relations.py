import csv
import io
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cmdb.storage.connection import connect
from cmdb.storage.schema import init
from cmdb.services.placement import place
from cmdb.services import (
    assets,
    rooms,
    racks as rack_service,
    relations as rel,
    exports,
)


class RelationTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "test.db"
        init(self.db)
        data = {
            "action": "create",
            "asset_tag": "A",
            "name": "=危险公式",
            "asset_type": "server",
            "u_height": 2,
            "management_ip": "",
            "status": "in_stock",
            "owner": "",
            "notes": "",
        }
        self.a = assets.asset_change(self.db, data)
        self.b = assets.asset_change(self.db, dict(data, asset_tag="B", name="设备B"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_constraints_and_delete(self):
        row = {
            "source_asset_id": self.a,
            "target_asset_id": self.b,
            "relation_type": "connects_to",
        }
        rid = rel.add(self.db, row)
        with self.assertRaises(ValueError):
            rel.add(self.db, row)
        with self.assertRaises(ValueError):
            rel.add(self.db, dict(row, target_asset_id=self.a))
        with self.assertRaises(ValueError):
            rel.add(self.db, dict(row, target_asset_id=999))
        with self.assertRaises(ValueError):
            assets.asset_change(self.db, {"action": "delete", "id": self.a})
        rel.delete(self.db, rid)
        assets.asset_change(self.db, {"action": "delete", "id": self.a})

    def test_csv_snapshot_and_formula(self):
        place(self.a, 41, self.db)
        rows = list(
            csv.DictReader(
                io.StringIO(exports.export_csv(self.db, "assets").decode("utf-8-sig"))
            )
        )
        self.assertEqual(rows[0]["name"], "'=危险公式")
        self.assertEqual((rows[0]["start_u"], rows[0]["end_u"]), ("41", "42"))
        racks = list(
            csv.DictReader(
                io.StringIO(exports.export_csv(self.db, "racks").decode("utf-8-sig"))
            )
        )
        self.assertEqual((racks[0]["used_u"], racks[0]["free_u"]), ("2", "40"))
        self.assertTrue(
            exports.export_csv(self.db, "relations").startswith(b"\xef\xbb\xbf")
        )


if __name__ == "__main__":
    unittest.main()
