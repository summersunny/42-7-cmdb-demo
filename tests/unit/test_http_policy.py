"""独立验证配置中的访问主机白名单，不开启网络端口。"""

from pathlib import Path
from types import SimpleNamespace
import unittest

from cmdb.config import Settings
from cmdb.web.handler import Handler


class HostPolicyTests(unittest.TestCase):
    def test_host_allowlist_and_port(self):
        handler = Handler.__new__(Handler)
        settings = Settings(
            "0.0.0.0", 9876, ("localhost", "192.0.2.10"), Path("unused.db")
        )
        handler.server = SimpleNamespace(
            server_port=9876, application=SimpleNamespace(settings=settings)
        )
        for host, expected in (
            ("localhost:9876", True),
            ("192.0.2.10:9876", True),
            ("attacker.example:9876", False),
            ("localhost:8765", False),
            ("localhost:bad", False),
            ("user@localhost:9876", False),
            ("localhost:9876/path", False),
            ("", False),
        ):
            with self.subTest(host=host):
                handler.headers = {"Host": host}
                self.assertEqual(handler.safe_host(), expected)
