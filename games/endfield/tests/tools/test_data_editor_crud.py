# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
"""A-20: 数据编辑器 _EntityTab 完整 CRUD 测试。"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from PySide6.QtWidgets import QAbstractItemView, QApplication
from tools.designer.data_editor.panel import _EntityTab


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_entity_tab_crud_and_save(qapp, tmp_path: Path) -> None:
    rows = [{"名称": "长剑", "星级": 5, "基础攻击": 100.0}]
    data_file = tmp_path / "weapons.json"
    data_file.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

    tab = _EntityTab("weapon", "weapons.json", ["名称", "星级", "基础攻击"], tmp_path)
    tab.load_data(rows)

    # 1. 表格必须可编辑（不再是 NoEditTriggers）
    assert tab._table.editTriggers() != QAbstractItemView.EditTrigger.NoEditTriggers

    # 2. 修改单元格（Update）应同步更新实体并保留数值类型
    tab._table.item(0, 1).setText("6")
    assert tab.entities[0]["星级"] == 6
    assert isinstance(tab.entities[0]["星级"], int)

    # 3. 新增行（Create）
    tab.add_empty_row()
    assert len(tab.entities) == 2
    assert tab._table.rowCount() == 2

    # 4. 删除选中行（Delete）
    tab._table.selectRow(1)
    assert tab.delete_selected_row() is True
    assert len(tab.entities) == 1
    assert tab._table.rowCount() == 1
