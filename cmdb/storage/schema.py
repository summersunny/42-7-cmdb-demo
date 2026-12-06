"""幂等建表和增量迁移：保留现有资产、位置与账号。"""

from cmdb.security.passwords import derive_password
from pathlib import Path
from contextlib import closing
import secrets
from cmdb.storage.connection import connect


def init_rooms(db):
    """建立默认机房并为旧机柜补齐归属。"""
    db.execute(
        "CREATE TABLE IF NOT EXISTS rooms(id INTEGER PRIMARY KEY,code TEXT NOT NULL UNIQUE,name TEXT NOT NULL)"
    )
    db.execute(
        "INSERT INTO rooms(code,name) SELECT 'ROOM-A','默认机房' WHERE NOT EXISTS(SELECT 1 FROM rooms)"
    )
    if "room_id" not in [row[1] for row in db.execute("PRAGMA table_info(racks)")]:
        db.execute("ALTER TABLE racks ADD COLUMN room_id INTEGER REFERENCES rooms(id)")
    db.execute(
        "UPDATE racks SET room_id=(SELECT id FROM rooms ORDER BY id LIMIT 1) WHERE room_id IS NULL"
    )
    db.commit()


def init_relations(db):
    """建立关系表，约束关联端点与唯一性。"""
    db.execute(
        """CREATE TABLE IF NOT EXISTS asset_relations(
      id INTEGER PRIMARY KEY, source_asset_id INTEGER NOT NULL REFERENCES assets(id),
      target_asset_id INTEGER NOT NULL REFERENCES assets(id),
      relation_type TEXT NOT NULL CHECK(relation_type IN ('connects_to','depends_on')),
      CHECK(source_asset_id<>target_asset_id), UNIQUE(source_asset_id,target_asset_id,relation_type))"""
    )
    db.commit()


def init_accounts(db):
    """Create local accounts once; preserve existing credentials and roles."""
    db.execute(
        """CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE,
        salt BLOB NOT NULL, password_hash BLOB NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('viewer','editor')),
        is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)))"""
    )
    for username, password, role in (
        ("editor", "cmdb-editor", "editor"),
        ("viewer", "cmdb-viewer", "viewer"),
    ):
        if db.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
            continue
        salt = secrets.token_bytes(16)
        digest = derive_password(password, salt)
        db.execute(
            "INSERT INTO users(username,salt,password_hash,role) VALUES(?,?,?,?)",
            (username, salt, digest, role),
        )


def init(path):
    """创建缺失结构并补齐旧库字段；不清空现有数据。"""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(path)) as db, db:
        db.executescript(
            """
        CREATE TABLE IF NOT EXISTS racks(id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE);
        CREATE TABLE IF NOT EXISTS assets(id INTEGER PRIMARY KEY, asset_tag TEXT UNIQUE NOT NULL,
          name TEXT NOT NULL, asset_type TEXT NOT NULL, u_height INTEGER NOT NULL CHECK(u_height BETWEEN 1 AND 42),
          management_ip TEXT UNIQUE, status TEXT NOT NULL, owner TEXT NOT NULL, notes TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS placements(asset_id INTEGER PRIMARY KEY REFERENCES assets(id),
          rack_id INTEGER NOT NULL REFERENCES racks(id), start_u INTEGER NOT NULL CHECK(start_u BETWEEN 1 AND 42));
        INSERT INTO racks(code) SELECT 'R-A01' WHERE NOT EXISTS (SELECT 1 FROM racks);
        """
        )
        init_rooms(db)
        init_accounts(db)
        db.commit()
        init_relations(db)
        for table in ("assets", "racks"):
            if "version" not in [
                r[1] for r in db.execute(f"PRAGMA table_info({table})")
            ]:
                db.execute(
                    f"ALTER TABLE {table} ADD COLUMN version INTEGER NOT NULL DEFAULT 1"
                )
        db.executescript(
            """
        CREATE TRIGGER IF NOT EXISTS asset_version_update AFTER UPDATE ON assets WHEN NEW.version=OLD.version BEGIN
          UPDATE assets SET version=OLD.version+1 WHERE id=NEW.id;
          UPDATE racks SET version=version+1 WHERE id IN (SELECT rack_id FROM placements WHERE asset_id=NEW.id);
        END;
        CREATE TRIGGER IF NOT EXISTS placement_insert AFTER INSERT ON placements BEGIN
          UPDATE assets SET version=version+1 WHERE id=NEW.asset_id;
          UPDATE racks SET version=version+1 WHERE id=NEW.rack_id;
        END;
        CREATE TRIGGER IF NOT EXISTS placement_delete AFTER DELETE ON placements BEGIN
          UPDATE assets SET version=version+1 WHERE id=OLD.asset_id;
          UPDATE racks SET version=version+1 WHERE id=OLD.rack_id;
        END;
        CREATE TRIGGER IF NOT EXISTS placement_update AFTER UPDATE ON placements BEGIN
          UPDATE assets SET version=version+1 WHERE id=NEW.asset_id;
          UPDATE racks SET version=version+1 WHERE id IN (OLD.rack_id,NEW.rack_id);
        END;
        CREATE TRIGGER IF NOT EXISTS rack_version_update AFTER UPDATE ON racks WHEN NEW.version=OLD.version BEGIN
          UPDATE racks SET version=OLD.version+1 WHERE id=NEW.id;
        END;
        """
        )
