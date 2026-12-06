"""启动装配：读取配置、初始化数据库、创建服务器、关闭资源。"""

import argparse
from pathlib import Path
from cmdb.config import DEFAULT_CONFIG, load_settings
from cmdb.storage.schema import init
from cmdb.web.server import create_server


def main():
    parser = argparse.ArgumentParser(description="CMDB-42demo")
    parser.add_argument(
        "--config", type=Path, default=DEFAULT_CONFIG, help="TOML 配置文件路径"
    )
    options = parser.parse_args()
    try:
        settings = load_settings(options.config)
    except (OSError, ValueError) as exc:
        parser.error(f"配置加载失败：{exc}")
    init(settings.database)
    try:
        server = create_server(settings)
    except OSError as exc:
        parser.exit(1, f"无法监听 {settings.host}:{settings.port}：{exc}\n")
    with server:
        print(f"CMDB-42demo 监听 {settings.host}:{settings.port}", flush=True)
        print(f"访问 {settings.browser_url}，按 Ctrl+C 停止。", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
