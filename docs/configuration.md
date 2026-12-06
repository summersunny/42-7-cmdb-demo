# 配置与运行

## 运行要求

使用 Python 3.11 或更新版本，无需安装额外依赖。在项目所在文件夹运行：

```powershell
python app.py
```

默认访问 <http://127.0.0.1:8765>，按 `Ctrl+C` 停止服务。

## 修改配置

服务默认读取 `config/settings.toml`，修改后重启生效：

```toml
[server]
host = "127.0.0.1"
port = 8765
allowed_hosts = ["127.0.0.1", "localhost"]

[database]
path = "data/cmdb.sqlite3"
```

| 配置项 | 含义 |
| --- | --- |
| server.host | 服务监听地址，填写 IPv4 或 localhost；127.0.0.1 仅本机访问 |
| server.port | 服务端口，填写 1～65535 的整数 |
| server.allowed_hosts | 允许浏览器访问时使用的主机名或 IP，不含协议、端口或路径 |
| database.path | 数据库文件路径，可使用相对于项目所在文件夹的路径或绝对路径 |

请保留配置中的所有字段。端口直接填写数字，不加引号。Windows 路径建议使用正斜杠，例如 `D:/CMDB/data/cmdb.sqlite3`。

如需使用另一份配置，将现有文件复制并修改后指定：

```powershell
python app.py --config config/local.toml
```

## 局域网访问

例如，服务器的实际 IP 为 `192.168.1.20`，希望使用端口 `8080`：

```toml
[server]
host = "0.0.0.0"
port = 8080
allowed_hosts = ["127.0.0.1", "localhost", "192.168.1.20"]

[database]
path = "data/cmdb.sqlite3"
```

重启后，其他设备访问 `http://192.168.1.20:8080`。请替换为实际 IP，并确认服务器防火墙允许该端口。`0.0.0.0` 表示监听全部 IPv4 网卡，浏览器应使用服务器的实际地址。

## 数据库和账号

默认使用 `data/cmdb.sqlite3`。如需空库，将 database.path 改为一个不存在的文件路径，服务启动时会自动创建数据库、默认机房、机柜和账号。已有数据库会保留原有数据。

初始账号及密码见 [README](../README.md)。服务重启或长时间未操作后可能需要重新登录；正在进行的文件导入也需要重新预检。

## 备份和恢复

先停止服务，再复制实际使用的数据库文件。例如默认配置可使用：

```powershell
Copy-Item -LiteralPath data/cmdb.sqlite3 -Destination data/cmdb-backup.sqlite3
```

恢复前先另存当前数据库，再将已核对的备份复制回配置指定的数据库路径，随后启动服务。使用自定义数据库路径时，相应调整备份和恢复路径。

## 常见问题

- **配置加载失败**：检查字段名、引号、数值及 TOML 格式。
- **无法启动或无法监听**：检查端口是否占用、监听地址是否属于本机。
- **浏览器无法访问**：核对地址、端口、允许主机列表和防火墙设置。
- **无法修改数据**：确认使用 editor 账号，重新登录后重试。
- **提示数据已变化**：刷新页面，载入最新数据后再操作。
- **保存失败**：检查数据库所在位置是否可写，以及是否有其他程序正在修改同一数据库。
