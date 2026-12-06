import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cmdb.storage.connection import connect
from cmdb.storage.schema import init
from cmdb.storage.queries import racks, snapshot
from cmdb.services.placement import place, unplace
from cmdb.services import assets, rooms, racks as rack_service


class BusinessTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "test.db"
        init(self.db)

    def tearDown(self):
        self.tmp.cleanup()

    def test_rooms_preserve_existing_racks(self):
        new = rooms.room_change(
            self.db, {"action": "create", "code": "room-b", "name": "第二机房"}
        )
        rack_service.rack_room(self.db, 1, new)
        self.assertEqual(racks(self.db)[0]["room_id"], new)
        with self.assertRaises(ValueError):
            rooms.room_change(self.db, {"action": "delete", "id": new})
        init(self.db)
        self.assertEqual(racks(self.db)[0]["room_id"], new)

    def test_assets_rules(self):
        asset = {
            "action": "create",
            "asset_tag": "as-1",
            "name": "服务器",
            "asset_type": "server",
            "u_height": 2,
            "management_ip": "192.0.2.1",
            "status": "in_stock",
            "owner": "",
            "notes": "",
        }
        aid = assets.asset_change(self.db, asset)
        edit = dict(asset, action="edit", id=aid, name="更新名称")
        assets.asset_change(self.db, edit)
        place(aid, 1, self.db)
        with self.assertRaises(ValueError):
            assets.asset_change(self.db, dict(edit, u_height=3, status="in_service"))
        with self.assertRaises(ValueError):
            assets.asset_change(self.db, {"action": "delete", "id": aid})
        unplace(aid, self.db)
        assets.asset_change(self.db, {"action": "delete", "id": aid})
        self.assertEqual(snapshot(self.db), [])


if __name__ == "__main__":
    unittest.main()
