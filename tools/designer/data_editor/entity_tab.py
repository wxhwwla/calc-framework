# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0
# 数据录入面板 — 单实体表格标签页（支持 CRUD 编辑）。

from __future__ import annotations

import json
from pathlib import Path

from calc_framework.logging import get_logger
from calc_framework.ui.i18n import tr
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QLabel,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

_logger = get_logger(__name__)


class _EntityTab(QWidget):
    """_EntityTab 类。"""

    def __init__(
        self,
        entity_type: str,
        filename: str,
        columns: list[str],
        data_dir: Path,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)

        self._entity_type = entity_type

        self._filename = filename

        self._columns = columns

        self._data_dir = data_dir

        self._entities: list[dict] = []
        self._loading_table = False

        self._build_ui()

    def _build_ui(self) -> None:
        """_build_ui 实现。"""
        layout = QVBoxLayout(self)

        layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Vertical)

        table_container = QWidget()

        table_layout = QVBoxLayout(table_container)

        table_layout.setContentsMargins(0, 0, 0, 0)

        self._table = QTableWidget()

        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)

        self._table.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
        )

        self._table.setAlternatingRowColors(True)

        self._table.currentItemChanged.connect(self._on_select)
        self._table.itemChanged.connect(self._on_cell_changed)

        table_layout.addWidget(self._table)

        self._count_label = QLabel(tr("desktop.packDesigner.rowCountFmt", n=0))

        table_layout.addWidget(self._count_label)

        splitter.addWidget(table_container)

        detail_splitter = QSplitter(Qt.Orientation.Horizontal)

        self._detail_text = QTextEdit()

        self._detail_text.setPlaceholderText(tr("desktop.packDesigner.entityDetailPlaceholder"))

        self._detail_text.setReadOnly(True)

        detail_splitter.addWidget(self._detail_text)

        self._skill_tree = QTreeWidget()

        self._skill_tree.setHeaderLabels(
            [
                tr("desktop.packDesigner.skillTreeColSkill"),
                tr("desktop.packDesigner.skillTreeColValue"),
            ]
        )

        self._skill_tree.setAlternatingRowColors(True)

        detail_splitter.addWidget(self._skill_tree)

        detail_splitter.setSizes([400, 400])

        splitter.addWidget(detail_splitter)

        splitter.setSizes([300, 400])

        layout.addWidget(splitter)

    def load_data(self, data: list[dict]) -> None:
        """load_data 实现。

        Args:
            data: 参数描述。

        Returns:
            返回值描述。
        """
        self._entities = data

        self._refresh_table()

    def load_from_file(self, path: str | Path) -> bool:
        """load_from_file 实现。

        Args:
            path: 参数描述。

        Returns:
            返回值描述。
        """
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)

            if isinstance(data, list):
                self._entities = data

                self._refresh_table()

                return True

        except Exception:
            _logger.warning("加载 JSON 数据失败", exc_info=True)
            pass

        return False

    def _refresh_table(self) -> None:
        """_refresh_table 实现。"""
        self._loading_table = True
        try:
            self._table.setRowCount(0)

            self._table.setColumnCount(len(self._columns))

            self._table.setHorizontalHeaderLabels(self._columns)

            for row_idx, entity in enumerate(self._entities):
                self._table.insertRow(row_idx)

                for col_idx, col in enumerate(self._columns):
                    val = entity.get(col, "")
                    is_complex = isinstance(val, list | dict)

                    if isinstance(val, list):
                        val = f"[{len(val)} 项]"
                    elif isinstance(val, dict):
                        val = f"{{{len(val)} 项}}"
                    elif isinstance(val, float | int):
                        val = str(val)

                    item = QTableWidgetItem(str(val))
                    item.setData(Qt.ItemDataRole.UserRole, row_idx)
                    if is_complex:
                        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)

                    self._table.setItem(row_idx, col_idx, item)

            self._table.horizontalHeader().setStretchLastSection(True)

            self._count_label.setText(tr("desktop.packDesigner.rowCountFmt", n=len(self._entities)))
        finally:
            self._loading_table = False

    def _on_cell_changed(self, item: QTableWidgetItem) -> None:
        """单元格编辑后同步回写 self._entities（保留数值类型）。"""
        if self._loading_table:
            return
        row = item.row()
        col_idx = item.column()
        if row < 0 or row >= len(self._entities) or col_idx < 0 or col_idx >= len(self._columns):
            return
        col = self._columns[col_idx]
        old_val = self._entities[row].get(col)
        if isinstance(old_val, list | dict):
            return
        text = item.text().strip()
        new_val: object = text
        if isinstance(old_val, bool):
            new_val = text.lower() in ("true", "1", "yes")
        elif isinstance(old_val, int):
            try:
                new_val = int(text)
            except ValueError:
                try:
                    new_val = float(text)
                except ValueError:
                    new_val = text
        elif isinstance(old_val, float):
            try:
                new_val = float(text)
            except ValueError:
                new_val = text
        self._entities[row][col] = new_val
        self._show_detail(self._entities[row])

    def add_empty_row(self) -> None:
        """在末尾新增一条空实体记录并刷新表格。"""
        row_data: dict[str, object] = {}
        for col in self._columns:
            row_data[col] = ""
        self._entities.append(row_data)
        self._refresh_table()
        self._table.selectRow(len(self._entities) - 1)

    def delete_selected_row(self) -> bool:
        """删除当前选中的实体行并刷新表格。"""
        row = self._table.currentRow()
        if row < 0 or row >= len(self._entities):
            return False
        del self._entities[row]
        self._refresh_table()
        if self._entities:
            self._table.selectRow(min(row, len(self._entities) - 1))
        else:
            self._detail_text.clear()
            self._skill_tree.clear()
        return True

    def _on_select(self, current: QTableWidgetItem | None, _previous: QTableWidgetItem | None) -> None:
        """_on_select 实现。"""
        if current is None:
            self._detail_text.clear()

            self._skill_tree.clear()

            return

        row = current.data(Qt.ItemDataRole.UserRole)

        if row is None or row < 0 or row >= len(self._entities):
            return

        entity = self._entities[row]

        self._show_detail(entity)

    def _show_detail(self, entity: dict) -> None:
        """_show_detail 实现。"""
        lines: list[str] = []

        for key, val in entity.items():
            if key == "技能":
                continue

            if isinstance(val, list):
                if all(isinstance(v, int | float) for v in val):
                    if len(val) <= 10:
                        lines.append(f"{key}: {val}")

                    else:
                        lines.append(f"{key}: [{len(val)} 级], 范围 {val[0]}~{val[-1]}")

                else:
                    lines.append(f"{key}: [{len(val)} 项]")

            elif isinstance(val, dict):
                lines.append(f"{key}: {{{len(val)} 字段}}")

            else:
                lines.append(f"{key}: {val}")

        self._detail_text.setPlainText("\n".join(lines))

        self._skill_tree.clear()

        skills = entity.get("技能", [])

        if not skills:
            QTreeWidgetItem(self._skill_tree, ["（无技能）", ""])

            return

        for sk in skills:
            sk_name = sk.get("名称", "?")

            sk_tag = sk.get("标签", "")

            sk_pct = sk.get("百分比", False)

            label = sk_name

            if sk_tag:
                label += f" ({sk_tag})"

            sk_item = QTreeWidgetItem(self._skill_tree, [label, f"百分比={sk_pct}"])

            segments = sk.get("段", [])

            for seg_idx, seg in enumerate(segments, start=1):
                rates = seg.get("倍率", [])

                dt = seg.get("伤害类型", "")

                seg_label = f"第{seg_idx}段"

                if dt:
                    seg_label += f" [{dt}]"

                seg_val = str(rates) if len(rates) <= 10 else f"[{len(rates)} 级] {rates[0]}~{rates[-1]}"

                QTreeWidgetItem(sk_item, [seg_label, seg_val])

    @property
    def entities(self) -> list[dict]:
        """entities 实现。"""
        return self._entities

    @property
    def selected_entity(self) -> dict | None:
        """selected_entity 实现。"""
        current = self._table.currentItem()

        if current is None:
            return None

        row = current.data(Qt.ItemDataRole.UserRole)

        if row is None or row < 0 or row >= len(self._entities):
            return None

        return self._entities[row]
