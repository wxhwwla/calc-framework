# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
"""A-21: 布局设计器 user_input.* 识别与 tab 分页往返测试。"""

from __future__ import annotations

import os

import pytest
from PySide6.QtWidgets import QApplication
from tools.designer.layout_editor.canvas import LayoutCanvasPanel


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_layout_editor_preserves_user_input_and_tab(qapp) -> None:
    canvas = LayoutCanvasPanel()
    raw_layout = {
        "schema_version": "ui-v1",
        "name": "测试布局",
        "description": "",
        "sections": [
            {
                "id": "s_in",
                "type": "inputs",
                "title": "输入区",
                "tab": "计算",
                "columns": 2,
                "variables": ["character.攻击力", "user_input.暴击率", "user.自定义"],
                "outputs": [],
            },
            {
                "id": "s_out",
                "type": "outputs",
                "title": "乘区明细",
                "tab": "乘区明细",
                "columns": 1,
                "variables": [],
                "outputs": ["最终伤害"],
            },
        ],
    }

    canvas._load_layout_to_canvas(raw_layout)
    exported = canvas._build_layout_data()
    by_id = {sec["id"]: sec for sec in exported["sections"]}

    assert by_id["s_in"]["variables"] == [
        "character.攻击力",
        "user_input.暴击率",
        "user.自定义",
    ]
    assert by_id["s_in"]["tab"] == "计算"
    assert by_id["s_out"]["tab"] == "乘区明细"
    assert by_id["s_out"]["outputs"] == ["最终伤害"]
