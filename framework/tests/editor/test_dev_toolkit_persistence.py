# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
"""A-19: 冻结版开发者工具箱持久化目录测试。"""

from __future__ import annotations

import sys
from pathlib import Path

from calc_framework.dev_toolkit import pages_common


def test_persistent_workspace_root_uses_exe_dir_when_frozen(monkeypatch, tmp_path: Path) -> None:
    fake_exe = tmp_path / "dist" / "开发者工具箱.exe"
    fake_exe.parent.mkdir(parents=True)
    fake_exe.write_text("", encoding="utf-8")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(fake_exe))
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "_MEI123"), raising=False)

    assert pages_common.get_persistent_workspace_root() == fake_exe.parent


def test_persistent_workspace_root_uses_repo_root_in_dev(monkeypatch) -> None:
    monkeypatch.delattr(sys, "frozen", raising=False)
    assert pages_common.get_persistent_workspace_root() == pages_common._REPO_ROOT


def test_dev_toolkit_registers_formula_inverse_page(monkeypatch) -> None:
    import os

    from PySide6.QtWidgets import QApplication

    import calc_framework.dev_toolkit.pages  # noqa: F401
    from calc_framework.dev_toolkit import main_window

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    assert app is not None

    assert "formula_inverse" in main_window._PAGE_REGISTRY
    assert "formula_inverse" in main_window._TAB_KEY_MAP
    page_cls = main_window._PAGE_REGISTRY["formula_inverse"]
    page = page_cls()
    assert page is not None
    assert hasattr(page, "_tab")
