# SPDX-License-Identifier: GPL-3.0-or-later
# MiHome-macOS: 米家设备的 macOS 桌面控制端
# 基于 huanyuejue/MiHome-Windows (GPL-3.0-or-later) 移植
"""人脸识别事件面板：展示 Frigate 回传的识别结果。"""

from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from app.core import face_events_store
from app.ui.si_theme import (
    SiColors,
    secondary_button_qss,
    themed_label,
)


class FaceEventsPanel(QFrame):
    """定时刷新的人脸识别记录列表。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("faceEventsPanel")
        self._adaptive_height = True
        self.setMinimumHeight(240)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        title = themed_label("最近识别", SiColors.TEXT_PRIMARY)
        title.setStyleSheet(f"color: {SiColors.TEXT_PRIMARY}; font-weight: bold; font-size: 10pt;")
        header.addWidget(title, 1)
        clear = QPushButton("清空")
        clear.setCursor(Qt.CursorShape.PointingHandCursor)
        clear.setStyleSheet(secondary_button_qss("4px 10px", 7, "8pt"))
        clear.clicked.connect(self._clear)
        header.addWidget(clear)
        root.addLayout(header)

        self._empty = QLabel("暂无识别记录")
        self._empty.setStyleSheet(
            f"color: {SiColors.TEXT_SECONDARY}; background: transparent; font-size: 9pt;")
        root.addWidget(self._empty)

        self._list = QListWidget()
        self._list.setStyleSheet(
            f"QListWidget {{ background: transparent; border: none; "
            f"color: {SiColors.TEXT_PRIMARY}; }}"
            f"QListWidget::item {{ padding: 6px 4px; border-bottom: 1px solid {SiColors.LINE}; }}")
        root.addWidget(self._list, 1)
        self._list.hide()

        self._timer = QTimer(self)
        self._timer.setInterval(3000)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        self.refresh()

    def refresh(self) -> None:
        events = face_events_store.list_events(50)
        self._list.clear()
        if not events:
            self._empty.show()
            self._list.hide()
            return

        self._empty.hide()
        self._list.show()
        for event in events:
            person = event.get("person") or "未知"
            score = event.get("score") or 0.0
            camera = event.get("camera") or ""
            try:
                stamp = datetime.fromtimestamp(float(event.get("timestamp") or 0)).strftime("%H:%M:%S")
            except (TypeError, ValueError, OSError):
                stamp = ""
            label = f"{person}  {float(score) * 100:.0f}%  ·  {camera}  ·  {stamp}".strip()
            item = QListWidgetItem(label)
            item.setToolTip(f"识别对象：{person}\n置信度：{float(score) * 100:.1f}%\n摄像头：{camera}")
            self._list.addItem(item)

    def _clear(self) -> None:
        face_events_store.clear()
        self.refresh()
