# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
"""搜索历史记录存储与校验（最近 10 次）。"""

from __future__ import annotations

import json
import threading

from api.internal.persistent_store import load_list, save_list
from fastapi import HTTPException

_MAX_HISTORY_ENTRY_BYTES = 1024 * 100  # 100KB 单条上限
_SEARCH_STORE_KEY = "search_history"
_search_history: list[dict] = load_list(_SEARCH_STORE_KEY)
_search_history_lock = threading.Lock()


def list_search_history() -> list[dict]:
    """获取搜索历史列表。"""
    return list(reversed(_search_history))


def validate_history_entry(entry: object) -> dict:
    """校验搜索历史记录条目的基本合法性。"""
    if not isinstance(entry, dict):
        raise HTTPException(status_code=400, detail="历史记录必须是一个 JSON 对象")
    raw = json.dumps(entry, ensure_ascii=False)
    if len(raw.encode("utf-8")) > _MAX_HISTORY_ENTRY_BYTES:
        raise HTTPException(status_code=413, detail=f"单条历史记录不能超过 {_MAX_HISTORY_ENTRY_BYTES // 1024}KB")
    return dict(entry)


def save_search_history(entry: dict) -> dict[str, str]:
    """保存一次搜索记录。"""
    with _search_history_lock:
        _search_history.append(entry)
        while len(_search_history) > 10:
            _search_history.pop(0)
        save_list(_SEARCH_STORE_KEY, _search_history)
    return {"message": "ok"}
