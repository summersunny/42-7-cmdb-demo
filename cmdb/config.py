"""加载并校验 TOML；所有数据路径以工程根目录为基准。"""

from dataclasses import dataclass
import ipaddress
import re
from pathlib import Path
import tomllib

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "settings.toml"


@dataclass(frozen=True)
class Settings:
    """启动后保持不变的配置，不通过模块全局变量修改。"""

    host: str
    port: int
    allowed_hosts: tuple[str, ...]
    database: Path
    static_dir: Path = PROJECT_ROOT / "web"

    @property
    def browser_url(self) -> str:
        host = "127.0.0.1" if self.host == "0.0.0.0" else self.host
        return f"http://{host}:{self.port}"


def load_settings(path: Path = DEFAULT_CONFIG) -> Settings:
    """配置有缺失、拼写错误或非法值时，在建库和监听之前失败。"""
    with Path(path).open("rb") as file:
        document = tomllib.load(file)
    if set(document) != {"server", "database"}:
        raise ValueError("配置必须且只能包含 server 和 database 两个节")
    server, database = document["server"], document["database"]
    if not isinstance(server, dict) or set(server) != {"host", "port", "allowed_hosts"}:
        raise ValueError("server 须包含 host、port、allowed_hosts")
    if not isinstance(database, dict) or set(database) != {"path"}:
        raise ValueError("database 须包含 path")
    host, port, allowed = server["host"], server["port"], server["allowed_hosts"]
    if not isinstance(host, str):
        raise ValueError("host 须为 IPv4 地址或 localhost")
    if host != "localhost":
        try:
            ipaddress.IPv4Address(host)
        except ipaddress.AddressValueError as exc:
            raise ValueError("host 须为 IPv4 地址或 localhost") from exc
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("port 须为 1～65535 的整数")
    if not isinstance(allowed, list) or not allowed:
        raise ValueError("allowed_hosts 须为非空主机名数组")
    for name in allowed:
        if not isinstance(name, str) or not re.fullmatch(
            r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?", name
        ):
            raise ValueError(
                "allowed_hosts 只能填写主机名或 IPv4，不含协议、端口或通配符"
            )
    db_path = database["path"]
    if not isinstance(db_path, str) or not db_path.strip():
        raise ValueError("database.path 须为非空路径")
    db_path = Path(db_path)
    if not db_path.is_absolute():
        db_path = PROJECT_ROOT / db_path
    hosts = {name.lower() for name in allowed}
    if host != "0.0.0.0":
        hosts.add(host.lower())
    return Settings(host, port, tuple(sorted(hosts)), db_path.resolve())
