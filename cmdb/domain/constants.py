"""API 标识及资产导入字段约定。"""

API_VERSION = "racks-6"
FIELDS = [
    "asset_tag",
    "name",
    "asset_type",
    "u_height",
    "management_ip",
    "status",
    "owner",
    "notes",
]
TYPES = {"server", "switch", "storage", "other"}
STATUSES = {"in_stock", "maintenance", "retired"}
