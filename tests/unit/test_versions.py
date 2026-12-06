import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cmdb.domain.errors import Conflict, Problem
from cmdb.domain.constants import FIELDS
from cmdb.storage.connection import connect
from cmdb.storage.schema import init
from cmdb.storage.queries import racks, snapshot
from cmdb.services.placement import place
from cmdb.services import assets, rooms, racks as rack_service
from cmdb.services.imports import ImportPreviews
from cmdb.services.stats import stats


class VersionTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "test.db"
        init(self.db)
        self.data = {
            "action": "create",
            "asset_tag": "A",
            "name": "server",
            "asset_type": "server",
            "u_height": 2,
            "management_ip": "",
            "status": "in_stock",
            "owner": "",
            "notes": "",
        }
        self.a = assets.asset_change(self.db, self.data)

    def tearDown(self):
        self.tmp.cleanup()

    def test_stale_move_and_asset_edit(self):
        asset = snapshot(self.db)[0]
        rack = racks(self.db)[0]
        place(self.a, 1, self.db, 1, asset["version"], {"1": rack["version"]})
        with self.assertRaises(Conflict):
            place(self.a, 3, self.db, 1, asset["version"], {"1": rack["version"]})
        self.assertEqual(snapshot(self.db)[0]["start_u"], 1)
        with self.assertRaises(Conflict):
            assets.asset_change(
                self.db,
                dict(self.data, action="edit", id=self.a, version=asset["version"]),
            )
        self.assertEqual(
            stats(self.db)["racks"][0]["free_ranges"], [{"start_u": 3, "end_u": 42}]
        )

    def test_import_token_session_and_idempotence(self):
        preview = ImportPreviews()
        raw = (",".join(FIELDS) + "\nB,B,server,1,,in_stock,,\n").encode()
        token = preview.preview(raw, "session-a", self.db)["token"]
        with self.assertRaises(Problem):
            preview.commit(token, "session-b", self.db)
        first = preview.commit(token, "session-a", self.db)
        second = preview.commit(token, "session-a", self.db)
        self.assertEqual(first, second)
        self.assertTrue(first["committed"])
        self.assertEqual(len(snapshot(self.db)), 2)


if __name__ == "__main__":
    unittest.main()
