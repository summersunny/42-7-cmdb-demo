"""验证配置输入、工程相对路径以及应用状态隔离。"""

import os
from pathlib import Path
import tempfile
import unittest

from cmdb.application import Application
from cmdb.config import PROJECT_ROOT, load_settings


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.config = Path(self.temp.name) / "settings.toml"

    def write_config(
        self, host="127.0.0.1", port="9876", database="data/custom.sqlite3"
    ):
        self.config.write_text(
            f'[server]\nhost = "{host}"\nport = {port}\n'
            f'allowed_hosts = ["localhost", "192.0.2.10"]\n'
            f'[database]\npath = "{database}"\n',
            encoding="utf-8",
        )

    def test_loads_address_port_and_path_from_file(self):
        self.write_config(host="0.0.0.0")
        settings = load_settings(self.config)
        self.assertEqual((settings.host, settings.port), ("0.0.0.0", 9876))
        self.assertIn("192.0.2.10", settings.allowed_hosts)
        self.assertEqual(settings.database, PROJECT_ROOT / "data/custom.sqlite3")

    def test_relative_database_path_does_not_follow_working_directory(self):
        self.write_config()
        original = Path.cwd()
        try:
            os.chdir(self.temp.name)
            settings = load_settings(self.config)
        finally:
            os.chdir(original)
        self.assertEqual(settings.database, PROJECT_ROOT / "data/custom.sqlite3")

    def test_rejects_invalid_configuration(self):
        for port in ("0", "65536", "true", '"8765"'):
            with self.subTest(port=port):
                self.write_config(port=port)
                with self.assertRaises(ValueError):
                    load_settings(self.config)
        self.write_config(host="http://localhost")
        with self.assertRaises(ValueError):
            load_settings(self.config)
        self.write_config()
        self.config.write_text(self.config.read_text().replace("port =", "ports ="))
        with self.assertRaises(ValueError):
            load_settings(self.config)

    def test_absolute_database_path_and_missing_file(self):
        database = (Path(self.temp.name) / "external.sqlite3").as_posix()
        self.write_config(database=database)
        self.assertEqual(load_settings(self.config).database, Path(database))
        with self.assertRaises(FileNotFoundError):
            load_settings(self.config.with_name("missing.toml"))

    def test_application_instances_do_not_share_sessions_or_previews(self):
        self.write_config()
        first, second = Application(load_settings(self.config)), Application(
            load_settings(self.config)
        )
        self.assertIsNot(first.sessions, second.sessions)
        self.assertIsNot(first.previews, second.previews)
