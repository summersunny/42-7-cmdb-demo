import sqlite3
import unittest
from cmdb.security import sessions as auth
from cmdb.storage.schema import init_accounts


class SessionTests(unittest.TestCase):

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        init_accounts(self.db)
        self.now = 0
        self.sessions = auth.Sessions(clock=lambda: self.now)

    def tearDown(self):
        self.db.close()

    def login(self, user, password):
        status, body, cookie = self.sessions.login(self.db, user, password)
        self.assertEqual(status, 200)
        return (body, cookie)

    def test_credentials_are_hashed_and_init_preserves_accounts(self):
        before = self.db.execute(
            "SELECT salt,password_hash FROM users WHERE username=?", ("editor",)
        ).fetchone()
        self.assertNotIn(b"cmdb-editor", before[1])
        init_accounts(self.db)
        self.assertEqual(
            before,
            self.db.execute(
                "SELECT salt,password_hash FROM users WHERE username=?", ("editor",)
            ).fetchone(),
        )
        self.assertEqual(self.sessions.login(self.db, "editor", "wrong")[0], 401)
        self.assertEqual(self.sessions.login(self.db, "unknown", "wrong")[0], 401)

    def test_viewer_csrf_permission_and_logout(self):
        body, cookie = self.login("viewer", "cmdb-viewer")
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertEqual(self.sessions.current(cookie)[0], 200)
        self.assertEqual(self.sessions.current(cookie, write=True)[0], 403)
        self.assertEqual(
            self.sessions.current(
                cookie, csrf=body["csrf_token"], write=True, editor=True
            )[0],
            403,
        )
        self.assertEqual(self.sessions.logout(cookie, body["csrf_token"])[0], 200)
        self.assertEqual(self.sessions.current(cookie)[0], 401)

    def test_editor_and_idle_expiration(self):
        body, cookie = self.login("editor", "cmdb-editor")
        self.assertEqual(
            self.sessions.current(
                cookie, csrf=body["csrf_token"], write=True, editor=True
            )[0],
            200,
        )
        self.now = auth.IDLE_SECONDS - 1
        self.assertEqual(self.sessions.current(cookie)[0], 200)
        self.now += auth.IDLE_SECONDS
        self.assertEqual(self.sessions.current(cookie)[0], 401)


if __name__ == "__main__":
    unittest.main()
