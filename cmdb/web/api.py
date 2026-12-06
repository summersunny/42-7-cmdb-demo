"""API 路由：鉴权后调用业务服务，不负责套接字和静态文件。"""

import json
import re
from contextlib import closing
from cmdb.domain.constants import API_VERSION
from cmdb.domain.errors import Problem, Conflict
from cmdb.security import sessions as auth
from cmdb.storage.connection import connect
from cmdb.storage.queries import snapshot, racks
from cmdb.services import assets, rooms, relations, exports, racks as rack_service
from cmdb.services.racks import change_rack
from cmdb.services.placement import place, unplace
from cmdb.services.stats import stats
from cmdb.rendering.rack import rack_svg


class ApiRoutes:
    """供 HTTP Handler 调用的读取和写入路由。"""

    def get_api(self):
        if self.path == "/api/health":
            return self.respond(200, {"api_version": API_VERSION})
        session_status, session = self.app.sessions.current(self.headers.get("Cookie"))
        if session_status != 200:
            return self.respond(session_status, session)
        if self.path == "/api/session":
            return self.respond(200, session)
        if self.path == "/api/assets":
            return self.respond(200, snapshot(self.app.settings.database))
        if self.path == "/api/racks":
            return self.respond(200, racks(self.app.settings.database))
        if self.path == "/api/stats":
            return self.respond(200, stats(self.app.settings.database))
        if self.path == "/api/rooms":
            return self.respond(200, rooms.rooms(self.app.settings.database))
        if self.path == "/api/relations":
            return self.respond(
                200, relations.list_relations(self.app.settings.database)
            )
        export_match = re.fullmatch(
            "/api/exports/(assets|racks|relations)\\.csv", self.path
        )
        if export_match:
            return self.respond(
                200,
                exports.export_csv(self.app.settings.database, export_match.group(1)),
                "text/csv; charset=utf-8",
            )
        match = re.fullmatch("/api/racks/(\\d+)/export\\.svg", self.path)
        if match:
            try:
                return self.respond(
                    200,
                    rack_svg(int(match.group(1)), self.app.settings.database),
                    "image/svg+xml; charset=utf-8",
                )
            except Problem as exc:
                return self.respond(404, {"error": str(exc)})
        return self.respond(404, {"error": "未找到"})

    def post_api(self, raw):
        if self.path == "/api/session/login":
            value = json.loads(raw)
            with closing(connect(self.app.settings.database)) as db:
                code, body, cookie = self.app.sessions.login(
                    db, value.get("username"), value.get("password")
                )
            return self.respond(code, body, cookie=cookie)
        if self.path == "/api/session/logout":
            code, body, cookie = self.app.sessions.logout(
                self.headers.get("Cookie"), self.headers.get("X-CSRF-Token")
            )
            return self.respond(code, body, cookie=cookie)
        code, session = self.app.sessions.current(
            self.headers.get("Cookie"),
            csrf=self.headers.get("X-CSRF-Token"),
            write=True,
            editor=True,
        )
        if code != 200:
            return self.respond(code, session)
        if self.path == "/api/import/preview":
            return self.respond(
                200,
                self.app.previews.preview(
                    raw,
                    auth.cookie_value(self.headers.get("Cookie")),
                    self.app.settings.database,
                ),
            )
        if self.path == "/api/import/commit":
            return self.respond(
                200,
                self.app.previews.commit(
                    json.loads(raw).get("token"),
                    auth.cookie_value(self.headers.get("Cookie")),
                    self.app.settings.database,
                ),
            )
        if self.path == "/api/place":
            value = json.loads(raw)
            if type(value.get("asset_version")) is not int or not isinstance(
                value.get("rack_versions"), dict
            ):
                raise Conflict("缺少版本信息，请刷新")
            place(
                value.get("asset_id"),
                value.get("start_u"),
                path=self.app.settings.database,
                rack_id=value.get("rack_id"),
                asset_version=value["asset_version"],
                rack_versions=value["rack_versions"],
            )
            return self.respond(200, {"ok": True})
        if self.path == "/api/unplace":
            value = json.loads(raw)
            if type(value.get("asset_version")) is not int or not isinstance(
                value.get("rack_versions"), dict
            ):
                raise Conflict("缺少版本信息，请刷新")
            unplace(
                value.get("asset_id"),
                path=self.app.settings.database,
                asset_version=value["asset_version"],
                rack_versions=value["rack_versions"],
            )
            return self.respond(200, {"ok": True})
        if self.path == "/api/racks":
            value = json.loads(raw)
            return self.respond(
                200,
                {
                    "id": change_rack(
                        value.get("action"),
                        value.get("code", ""),
                        value.get("rack_id"),
                        path=self.app.settings.database,
                    )
                },
            )
        if self.path == "/api/rooms":
            return self.respond(
                200,
                {"id": rooms.room_change(self.app.settings.database, json.loads(raw))},
            )
        if self.path == "/api/rack-room":
            value = json.loads(raw)
            rack_service.rack_room(
                self.app.settings.database, value.get("rack_id"), value.get("room_id")
            )
            return self.respond(200, {"ok": True})
        if self.path == "/api/assets/manage":
            value = json.loads(raw)
            if (
                value.get("action") in ("edit", "delete")
                and type(value.get("version")) is not int
            ):
                raise Conflict("缺少版本信息，请刷新")
            return self.respond(
                200, {"id": assets.asset_change(self.app.settings.database, value)}
            )
        if self.path == "/api/relations":
            return self.respond(
                200, {"id": relations.add(self.app.settings.database, json.loads(raw))}
            )
        if self.path == "/api/relations/delete":
            relations.delete(self.app.settings.database, json.loads(raw).get("id"))
            return self.respond(200, {"ok": True})
        return self.respond(404, {"error": "未找到"})
