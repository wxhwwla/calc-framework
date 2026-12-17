# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
"""流式搜索服务端取消令牌注册表。"""

from __future__ import annotations

import threading
from typing import Any

_ACTIVE_SEARCH_LOCK = threading.Lock()
_ACTIVE_SEARCH_TOKENS: dict[str, Any] = {}


def register_search_token(search_id: str, token: Any) -> None:
    """登记活跃搜索的取消令牌。"""
    with _ACTIVE_SEARCH_LOCK:
        _ACTIVE_SEARCH_TOKENS[search_id] = token


def unregister_search_token(search_id: str) -> None:
    """移除已结束搜索的取消令牌。"""
    with _ACTIVE_SEARCH_LOCK:
        _ACTIVE_SEARCH_TOKENS.pop(search_id, None)


def cancel_search_tokens(search_id: str | None = None) -> dict[str, Any]:
    """按 search_id 取消单个任务，或取消全部活跃搜索任务。"""
    with _ACTIVE_SEARCH_LOCK:
        if search_id is not None:
            token = _ACTIVE_SEARCH_TOKENS.get(search_id)
            if token is None:
                return {"cancelled": False, "search_id": search_id}
            token.cancel()
            return {"cancelled": True, "search_id": search_id}
        count = 0
        for token in _ACTIVE_SEARCH_TOKENS.values():
            token.cancel()
            count += 1
        return {"cancelled": count > 0, "cancelled_count": count}
