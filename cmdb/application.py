"""组合配置、会话和导入预检状态；每个服务器各持有一个实例。"""

from dataclasses import dataclass, field
from cmdb.config import Settings
from cmdb.security.sessions import Sessions
from cmdb.services.imports import ImportPreviews


@dataclass
class Application:
    settings: Settings
    sessions: Sessions = field(default_factory=Sessions)
    previews: ImportPreviews = field(default_factory=ImportPreviews)
