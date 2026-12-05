# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
"""静态文件挂载：未知前端路由回退到 ``index.html``（SPA 深链接）。"""

from __future__ import annotations

from pathlib import PurePosixPath

from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

__all__ = ["SPAStaticFiles"]


_NO_CACHE_FILES = frozenset({"", ".", "index.html", "sw.js", "registerSW.js"})


class SPAStaticFiles(StaticFiles):
    """静态文件服务；不存在的非 API 路径回退到 ``index.html``。

    ``StaticFiles(html=True)`` 只对目录请求返回 ``index.html``，直接访问
    ``/wjdlglr``、``/compute`` 等前端路由会 404。此子类在 404 时按 SPA
    规则回退，同时保留缺失静态资源（带扩展名）与未知 ``/api/`` 路径的 404。

    用法与 ``StaticFiles`` 相同，挂在根路径::

        app.mount("/", SPAStaticFiles(directory=dist, html=True))
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        normalized = path.replace("\\", "/")
        try:
            resp = await super().get_response(path, scope)
            if normalized in _NO_CACHE_FILES:
                resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            return resp
        except HTTPException as exc:
            if (
                exc.status_code == 404
                and scope.get("method") in {"GET", "HEAD"}
                and not normalized.startswith("api/")
                and "." not in PurePosixPath(normalized).name
            ):
                resp = await super().get_response("index.html", scope)
                resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
                return resp
            raise
