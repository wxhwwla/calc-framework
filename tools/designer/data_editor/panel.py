# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
"""数据录入面板 — 按实体类型分 tab 展示，字段级查看/编辑。



数据源随「数据模板」切换：终末地 adapter/data；明日方舟 BWIKI 解析 operators.json。

"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

if _project_root not in sys.path:
    sys.path.insert(0, _project_root)


from calc_framework.logging import get_logger
from calc_framework.ui.i18n import tr
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from tools.designer.data_editor.profiles import (
    ADAPTER_NAME_TO_PROFILE,
    PROFILES,
    data_dir_for_profile,
)

_logger = get_logger(__name__)


from tools.designer.data_editor.entity_tab import _EntityTab


class DataEditorPanel(QWidget):
    """DataEditorPanel 类。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)

        self._tabs: dict[str, _EntityTab] = {}

        self._dag_pkg: object | None = None

        self._profile_id = "endfield"

        self._build_ui()

        self._rebuild_tabs()

        self._init_dag()

    def _build_ui(self) -> None:
        """_build_ui 实现。"""
        layout = QVBoxLayout(self)

        toolbar = QHBoxLayout()

        toolbar.addWidget(QLabel(tr("desktop.packDesigner.dataProfileLabel")))

        self._profile_combo = QComboBox()

        for pid, prof in PROFILES.items():
            self._profile_combo.addItem(prof.label, pid)

        self._profile_combo.currentIndexChanged.connect(self._on_profile_combo_changed)

        toolbar.addWidget(self._profile_combo)

        refresh_btn = QPushButton(tr("desktop.packDesigner.reload"))

        refresh_btn.clicked.connect(self._reload_all)

        toolbar.addWidget(refresh_btn)

        save_btn = QPushButton(tr("desktop.packDesigner.saveChanges"))

        save_btn.clicked.connect(self._save_current)

        toolbar.addWidget(save_btn)

        add_row_btn = QPushButton("+ 新增行")
        add_row_btn.clicked.connect(self._add_row_current)
        toolbar.addWidget(add_row_btn)

        del_row_btn = QPushButton("- 删除行")
        del_row_btn.clicked.connect(self._delete_row_current)
        toolbar.addWidget(del_row_btn)

        validate_btn = QPushButton(tr("desktop.packDesigner.validate"))

        validate_btn.clicked.connect(self._validate_current)

        toolbar.addWidget(validate_btn)

        import_btn = QPushButton(tr("desktop.packDesigner.importJson"))

        import_btn.clicked.connect(self._import_json)

        toolbar.addWidget(import_btn)

        self._dag_verify_btn = QPushButton(tr("desktop.packDesigner.dagVerify"))

        self._dag_verify_btn.clicked.connect(self._dag_verify)

        self._dag_verify_btn.setEnabled(False)

        toolbar.addWidget(self._dag_verify_btn)

        toolbar.addStretch()

        layout.addLayout(toolbar)

        self._tab_widget = QTabWidget()

        self._tab_widget.currentChanged.connect(self._on_tab_changed)

        layout.addWidget(self._tab_widget, stretch=1)

    def _on_profile_combo_changed(self, index: int) -> None:
        """_on_profile_combo_changed 实现。"""
        pid = self._profile_combo.itemData(index)

        if pid:
            self.set_profile(str(pid))

    def set_profile(self, profile_id: str) -> None:
        """set_profile 实现。

        Args:
            profile_id: 参数描述。

        Returns:
            返回值描述。
        """
        if profile_id not in PROFILES:
            profile_id = "endfield"

        if profile_id == self._profile_id and self._tabs:
            return

        self._profile_id = profile_id

        keys = list(PROFILES.keys())

        combo_idx = keys.index(profile_id)

        if self._profile_combo.currentIndex() != combo_idx:
            self._profile_combo.blockSignals(True)

            self._profile_combo.setCurrentIndex(combo_idx)

            self._profile_combo.blockSignals(False)

        self._rebuild_tabs()

        self._init_dag()

    def sync_profile_from_adapter(self, adapter_name: str) -> None:
        """根据适配器名称同步到对应的 profile。"""
        pid = ADAPTER_NAME_TO_PROFILE.get(adapter_name)

        if pid:
            self.set_profile(pid)
        elif adapter_name in PROFILES:
            # 直接用适配器名称作为 profile ID
            self.set_profile(adapter_name)

    def get_profile_id(self) -> str:
        """get_profile_id 实现。"""
        return self._profile_id

    def _rebuild_tabs(self) -> None:
        """_rebuild_tabs 实现。"""
        profile = PROFILES[self._profile_id]

        data_dir = data_dir_for_profile(profile)

        self._tab_widget.clear()

        self._tabs.clear()

        for tab_name, filename, columns in profile.entity_tabs:
            tab = _EntityTab(tab_name, filename, columns, data_dir)

            self._tabs[tab_name] = tab

            self._tab_widget.addTab(tab, tab_name)

        self._auto_load()

        self._update_status()

        if self._tab_widget.count() > 0:
            self._on_tab_changed(0)

    def _data_dir(self) -> Path:
        """_data_dir 实现。"""
        return data_dir_for_profile(PROFILES[self._profile_id])

    def _on_tab_changed(self, index: int) -> None:
        """_on_tab_changed 实现。"""
        tab_name = self._tab_widget.tabText(index) if index >= 0 else ""

        self._dag_verify_btn.setEnabled(
            tab_name == "角色" and self._profile_id == "endfield",
        )

    def _init_dag(self) -> None:
        """_init_dag 实现。"""
        try:
            from calc_framework.config.adapter import AdapterPackage

            adapter_path = PROFILES[self._profile_id].adapter_dir

            if adapter_path.is_dir():
                self._dag_pkg = AdapterPackage(str(adapter_path))

        except Exception as exc:
            _logger.warning("加载 AdapterPackage 失败: %s", exc)
            self._dag_pkg = None

    def _dag_verify(self) -> None:
        """_dag_verify 实现。"""
        if self._dag_pkg is None:
            QMessageBox.warning(
                self,
                tr("desktop.packDesigner.dagNotLoadedTitle"),
                tr("desktop.packDesigner.dagNotLoadedMsg"),
            )

            return

        idx = self._tab_widget.currentIndex()

        if idx < 0:
            return

        tab = self._tabs.get("角色")

        if not tab:
            return

        entity = tab.selected_entity

        if entity is None:
            QMessageBox.information(self, tr("common.info"), tr("desktop.packDesigner.selectCharacterFirst"))

            return

        level = 90

        char_attrs = {}

        for attr in ("基础攻击力", "力量", "敏捷", "智识", "意志"):
            arr = entity.get(attr, [])

            if isinstance(arr, list) and len(arr) >= level:
                char_attrs[attr] = float(arr[level - 1])

        context = {
            "character": {
                "基础攻击": char_attrs.get("基础攻击力", 0),
                "力量": char_attrs.get("力量", 0),
                "敏捷": char_attrs.get("敏捷", 0),
                "智识": char_attrs.get("智识", 0),
                "意志": char_attrs.get("意志", 0),
                "暴击率": 0.05,
                "暴击伤害": 1.5,
            },
            "weapon": {
                "基础攻击": 0,
                "攻击力+": 0,
                "附加攻击力+": 0,
            },
            "equipment": {
                "攻击力平值": 0,
            },
            "enemy": {
                "防御": 100,
            },
            "computed": {
                "主能力平值加算": 0,
                "副能力平值加算": 0,
                "主能力百分比": 0,
                "副能力百分比": 0,
                "技能倍率": 1.0,
                "伤害加成": 0,
                "伤害减免": 0,
                "增幅": 0,
                "虚弱": 0,
                "庇护": 0,
                "脆弱": 0,
                "易伤": 0,
                "失衡易伤": 0,
                "抗性": 0,
                "非主控减伤": 0,
                "连击增伤": 0,
                "特殊乘区": 0,
                "力量加成值": 0,
                "敏捷加成值": 0,
                "智识加成值": 0,
                "意志加成值": 0,
            },
        }

        try:
            result = self._dag_pkg.dag_service.evaluate(context)

            lines = [f"=== DAG 验证结果: {entity.get('名称', '?')} Lv.{level} ===", ""]

            for out_name, out_val in result.outputs.items():
                lines.append(
                    f"  {out_name}: {out_val:.4f}" if isinstance(out_val, float) else f"  {out_name}: {out_val}"
                )

            lines.append("")

            lines.append("--- 全部节点值 ---")

            node_items = sorted(result.node_values.items(), key=lambda x: x[0])

            for node_id, val in node_items:
                lines.append(f"  {node_id}: {val:.4f}" if isinstance(val, float) else f"  {node_id}: {val}")

            QMessageBox.information(self, tr("desktop.packDesigner.dagVerify"), "\n".join(lines))

        except Exception as e:
            QMessageBox.critical(self, tr("desktop.packDesigner.dagEvalFailed"), str(e))

    def _auto_load(self) -> None:
        """_auto_load 实现。"""
        for _tab_name, tab in self._tabs.items():
            filepath = self._data_dir() / tab._filename

            if filepath.exists():
                tab.load_from_file(filepath)

        self._update_status()

    def _reload_all(self) -> None:
        """_reload_all 实现。"""
        self._auto_load()

        QMessageBox.information(
            self, tr("desktop.packDesigner.reloadDoneTitle"), tr("desktop.packDesigner.reloadDoneMsg")
        )

    def _current_entity_tab(self) -> _EntityTab | None:
        idx = self._tab_widget.currentIndex()
        if idx < 0:
            return None
        return self._tabs.get(self._tab_widget.tabText(idx))

    def _add_row_current(self) -> None:
        tab = self._current_entity_tab()
        if tab is not None:
            tab.add_empty_row()

    def _delete_row_current(self) -> None:
        tab = self._current_entity_tab()
        if tab is not None:
            tab.delete_selected_row()

    def _save_current(self) -> None:
        """_save_current 实现。"""
        idx = self._tab_widget.currentIndex()

        if idx < 0:
            return

        tab_name = self._tab_widget.tabText(idx)

        tab = self._tabs.get(tab_name)

        if not tab:
            return

        filepath = self._data_dir() / tab._filename

        try:
            filepath.parent.mkdir(parents=True, exist_ok=True)

            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(tab.entities, f, ensure_ascii=False, indent=2)

            QMessageBox.information(
                self,
                tr("desktop.packDesigner.saveOkTitle"),
                tr("desktop.packDesigner.saveOkMsg", path=filepath),
            )

        except Exception as e:
            QMessageBox.critical(self, tr("desktop.packDesigner.saveFailTitle"), str(e))

    def _validate_current(self) -> None:
        """_validate_current 实现。"""
        from tools.data_pipeline.validators.schema_check import validate_all

        idx = self._tab_widget.currentIndex()

        if idx < 0:
            return

        tab_name = self._tab_widget.tabText(idx)

        tab = self._tabs.get(tab_name)

        if not tab:
            return

        entities = tab.entities

        errors = validate_all(entities)  # type: ignore[arg-type]

        has_err = False

        lines: list[str] = []

        for idx_e, errs in errors:
            if errs:
                name = entities[idx_e].get("名称", f"[{idx_e}]")

                lines.append(f"✗ {name}:")

                for e in errs:
                    lines.append(f"    - {e}")

                has_err = True

        if has_err:
            QMessageBox.warning(
                self,
                tr("desktop.packDesigner.validateResultTitle"),
                "\n".join(lines) if lines else tr("desktop.packDesigner.validateHasErrors"),
            )

        else:
            QMessageBox.information(
                self,
                tr("desktop.packDesigner.validateOkTitle"),
                tr("desktop.packDesigner.validateOkMsg", n=len(entities)),
            )

    def _import_json(self) -> None:
        """_import_json 实现。"""
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("desktop.packDesigner.importJson"),
            "",
            "JSON Files (*.json);;All Files (*)",
        )

        if not path:
            return

        idx = self._tab_widget.currentIndex()

        if idx < 0:
            return

        tab_name = self._tab_widget.tabText(idx)

        tab = self._tabs.get(tab_name)

        if not tab:
            return

        if tab.load_from_file(path):
            QMessageBox.information(
                self,
                tr("desktop.packDesigner.importOkTitle"),
                tr(
                    "desktop.packDesigner.importOkMsg",
                    n=len(tab.entities),
                    tab=tab_name,
                ),
            )

        else:
            QMessageBox.warning(
                self,
                tr("desktop.packDesigner.importFailTitle"),
                tr("desktop.packDesigner.importFailMsg"),
            )

    def _update_status(self) -> None:
        """_update_status 实现。"""
        counts = []

        for tab_name, tab in self._tabs.items():
            counts.append(f"{tab_name}: {len(tab.entities)}")

        self.setWindowTitle(tr("desktop.packDesigner.dataEditorTitleFmt", counts=" | ".join(counts)))

    def get_data_files(self) -> dict[str, list]:
        """get_data_files 实现。"""
        result: dict[str, list] = {}

        for _tab_name, tab in self._tabs.items():
            stem = Path(tab._filename).stem

            key = stem.removesuffix("_standard") if stem.endswith("_standard") else stem

            result[key] = tab.entities

        return result
