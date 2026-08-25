"""공용 위젯 - 결과 테이블, 카드, 툴바 등."""
from __future__ import annotations

import webbrowser
from typing import Any, Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...auth import auth_service
from ...core import exporter


class Card(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")


def hline() -> QFrame:
    line = QFrame()
    line.setObjectName("Line")
    line.setFrameShape(QFrame.Shape.HLine)
    return line


def title_label(text: str, subtitle: str = "") -> QWidget:
    box = QWidget()
    layout = QVBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(2)
    lbl = QLabel(text)
    lbl.setObjectName("Title")
    layout.addWidget(lbl)
    if subtitle:
        sub = QLabel(subtitle)
        sub.setObjectName("Subtitle")
        sub.setWordWrap(True)
        layout.addWidget(sub)
    return box


class ResultTable(QTableWidget):
    """딕셔너리 목록을 표로 보여주고 복사/내보내기/링크열기를 지원."""

    row_activated = Signal(dict)

    LINK_COLUMNS = {"링크", "이미지", "썸네일"}
    NUMERIC_HINTS = (
        "수", "량", "가", "율", "순위", "지수", "일", "점수", "강도", "규모", "길이", "기여도",
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rows: list[dict[str, Any]] = []
        self._headers: list[str] = []
        self.setAlternatingRowColors(True)
        self.setSortingEnabled(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.verticalHeader().setVisible(False)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)
        self.doubleClicked.connect(self._on_double_click)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.horizontalHeader().setStretchLastSection(True)

    # -- 데이터 ---------------------------------------------------------
    def set_rows(self, rows: Sequence[dict[str, Any]], headers: Sequence[str] | None = None) -> None:
        self._rows = list(rows)
        self.setSortingEnabled(False)
        self.clear()

        if not self._rows:
            self.setRowCount(0)
            self.setColumnCount(0)
            return

        self._headers = list(headers) if headers else list(self._rows[0].keys())
        self.setColumnCount(len(self._headers))
        self.setRowCount(len(self._rows))
        self.setHorizontalHeaderLabels(self._headers)

        for r, row in enumerate(self._rows):
            for c, key in enumerate(self._headers):
                value = row.get(key, "")
                item = QTableWidgetItem()
                if isinstance(value, bool):
                    item.setData(Qt.ItemDataRole.DisplayRole, "O" if value else "")
                elif isinstance(value, (int, float)):
                    item.setData(Qt.ItemDataRole.DisplayRole, value)
                    item.setText(f"{value:,}" if isinstance(value, int) else f"{value:,.2f}")
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                else:
                    item.setText(str(value))
                item.setToolTip(str(value))
                self.setItem(r, c, item)

        self.setSortingEnabled(True)
        self.resizeColumnsToContents()
        for c in range(self.columnCount()):
            if self.columnWidth(c) > 320:
                self.setColumnWidth(c, 320)

    def rows(self) -> list[dict[str, Any]]:
        return list(self._rows)

    def headers(self) -> list[str]:
        return list(self._headers)

    def current_row_data(self) -> dict[str, Any] | None:
        idx = self.currentRow()
        if 0 <= idx < len(self._rows):
            # 정렬된 상태에서도 올바른 원본 행을 찾기 위해 표시값으로 매칭
            key = self._headers[0]
            value = self.item(idx, 0).text() if self.item(idx, 0) else ""
            for row in self._rows:
                if str(row.get(key, "")).replace(",", "") == value.replace(",", ""):
                    return row
            return self._rows[idx]
        return None

    # -- 동작 -----------------------------------------------------------
    def _on_double_click(self) -> None:
        row = self.current_row_data()
        if not row:
            return
        self.row_activated.emit(row)
        link = row.get("링크")
        if link:
            webbrowser.open(link)

    def _context_menu(self, pos) -> None:
        menu = QMenu(self)
        act_copy = QAction("선택 셀 복사", self)
        act_copy.triggered.connect(self.copy_selection)
        act_copy_row = QAction("선택 행 전체 복사", self)
        act_copy_row.triggered.connect(self.copy_rows)
        act_open = QAction("링크 열기", self)
        act_open.triggered.connect(self.open_link)
        act_export = QAction("엑셀로 내보내기", self)
        act_export.triggered.connect(self.export)
        menu.addActions([act_copy, act_copy_row, act_open])
        menu.addSeparator()
        menu.addAction(act_export)
        menu.exec(self.viewport().mapToGlobal(pos))

    def copy_selection(self) -> None:
        items = self.selectedItems()
        if not items:
            return
        rows: dict[int, list[str]] = {}
        for item in items:
            rows.setdefault(item.row(), []).append(item.text())
        text = "\n".join("\t".join(v) for _, v in sorted(rows.items()))
        QGuiApplication.clipboard().setText(text)

    def copy_rows(self) -> None:
        selected = {i.row() for i in self.selectedItems()}
        if not selected:
            return
        lines = ["\t".join(self._headers)]
        for r in sorted(selected):
            lines.append(
                "\t".join(
                    self.item(r, c).text() if self.item(r, c) else ""
                    for c in range(self.columnCount())
                )
            )
        QGuiApplication.clipboard().setText("\n".join(lines))

    def open_link(self) -> None:
        row = self.current_row_data()
        if row and row.get("링크"):
            webbrowser.open(row["링크"])

    def export(self, prefix: str = "결과") -> None:
        if not self._rows:
            QMessageBox.information(self, "안내", "내보낼 데이터가 없습니다.")
            return
        if not auth_service.can_export():
            QMessageBox.warning(
                self,
                "플랜 제한",
                "엑셀 내보내기는 베이직 플랜부터 사용할 수 있습니다.\n"
                "[내 계정] 탭에서 플랜을 확인하세요.",
            )
            return
        default = exporter.default_path(prefix if isinstance(prefix, str) else "결과")
        path, _ = QFileDialog.getSaveFileName(
            self, "저장 위치 선택", str(default), "엑셀 (*.xlsx);;CSV (*.csv)"
        )
        if not path:
            return
        data = [[row.get(h, "") for h in self._headers] for row in self._rows]
        if path.lower().endswith(".csv"):
            saved = exporter.to_csv(path, self._headers, data)
        else:
            saved = exporter.to_excel(path, self._headers, data)
        QMessageBox.information(self, "저장 완료", f"저장되었습니다.\n{saved}")


class SummaryBar(QWidget):
    """상단 요약 지표 표시줄."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(10)
        self._layout.addStretch()

    def set_items(self, items: dict[str, Any]) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for key, value in items.items():
            card = Card()
            box = QVBoxLayout(card)
            box.setContentsMargins(14, 8, 14, 8)
            box.setSpacing(0)
            k = QLabel(str(key))
            k.setObjectName("Hint")
            v = QLabel(f"{value:,}" if isinstance(value, int) else str(value))
            v.setObjectName("SectionTitle")
            box.addWidget(k)
            box.addWidget(v)
            self._layout.addWidget(card)
        self._layout.addStretch()


def primary_button(text: str) -> QPushButton:
    btn = QPushButton(text)
    btn.setObjectName("Primary")
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    return btn


def link_button(text: str) -> QPushButton:
    btn = QPushButton(text)
    btn.setObjectName("Link")
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setFlat(True)
    return btn
