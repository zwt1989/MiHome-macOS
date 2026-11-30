# SPDX-License-Identifier: GPL-3.0-or-later
# MiHome-macOS: 米家设备的 macOS 桌面控制端
# 基于 huanyuejue/MiHome-Windows (GPL-3.0-or-later) 移植
"""摄像头画面地址设置对话框。"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from app.ui.si_theme import (
    SiColors,
    primary_button_qss,
    secondary_button_qss,
    themed_label,
)


class CameraStreamDialog(QDialog):
    """为单个摄像头设置外部桥接的 RTSP/HLS 地址。"""

    def __init__(self, name: str, url: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"设置画面地址 · {name}")
        self.setMinimumWidth(480)
        self._url = (url or "").strip()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)

        hint = themed_label(
            "本项目不内置小米 P2P 取流。请先在外部部署 micam/Miloco 桥接，"
            "填入它输出的 RTSP/HLS 地址（go2rtc 的 HLS 地址通常更稳定）。",
            SiColors.TEXT_SECONDARY)
        hint.setWordWrap(True)
        lay.addWidget(hint)

        self._edit = QLineEdit(self._url)
        self._edit.setPlaceholderText("rtsp://192.168.1.10:8554/camera 或 http://.../hls.m3u8")
        self._edit.setStyleSheet(
            f"QLineEdit {{ background: {SiColors.SURFACE}; border: 1px solid {SiColors.LINE}; "
            f"border-radius: 8px; padding: 8px 10px; color: {SiColors.TEXT_PRIMARY}; }}"
            f"QLineEdit:focus {{ border-color: {SiColors.THEME}; }}")
        lay.addWidget(self._edit)

        self._error = QLabel("")
        self._error.setStyleSheet(f"color: {SiColors.WARN_TEXT}; background: transparent;")
        self._error.setWordWrap(True)
        lay.addWidget(self._error)

        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.setStyleSheet(secondary_button_qss("6px 16px", 8, "9pt"))
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)

        ok = QPushButton("保存")
        ok.setCursor(Qt.PointingHandCursor)
        ok.setStyleSheet(primary_button_qss("6px 16px", 8, "9pt"))
        ok.clicked.connect(self._accept)
        row.addWidget(ok)
        lay.addLayout(row)

    def _accept(self) -> None:
        url = self._edit.text().strip()
        prefixes = ("rtsp://", "rtsps://", "http://", "https://")
        if url and not url.lower().startswith(prefixes):
            self._error.setText("仅支持 rtsp://、rtsps://、http:// 或 https:// 地址")
            return
        self._url = url
        self.accept()

    def value(self) -> str:
        return self._url
