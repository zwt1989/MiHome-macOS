# SPDX-License-Identifier: GPL-3.0-or-later
# MiHome-macOS: 米家设备的 macOS 桌面控制端
# 基于 huanyuejue/MiHome-Windows (GPL-3.0-or-later) 移植
"""摄像头画面卡片：播放用户自建桥接（micam/Miloco）输出的 RTSP/HLS 流。

本项目不内置小米 P2P 协议栈：Miloco 许可证与 GPL 不兼容，因此只做
合规的流消费者。地址为空时显示引导文案，不发起任何网络请求。
"""

from PySide6.QtCore import QSize, QUrl, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
)

from app.ui.si_theme import (
    SiColors,
    themed_label,
    secondary_button_qss,
)


class CameraView(QFrame):
    """单个摄像头的画面区；播放/停止按钮由本控件自己管理。"""

    def __init__(self, url: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("cameraView")
        # 告诉 WorkbenchItemWrapper 这是自适应高度的媒体卡片
        self._adaptive_height = True
        self.setMinimumHeight(260)
        self._url = (url or "").strip()
        self._player = None
        self._video = None
        self._audio = None
        self._playing = False
        self._backend_error = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        self._stage = QFrame()
        self._stage.setObjectName("cameraStage")
        self._stage.setMinimumHeight(200)
        self._stage.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._stage.setStyleSheet(
            f"QFrame#cameraStage {{ background: #000; border-radius: 8px; }}")
        stage_lay = QVBoxLayout(self._stage)
        stage_lay.setContentsMargins(0, 0, 0, 0)

        self._placeholder = QLabel(
            "未设置画面地址\n请在「设置地址」中填入 micam/Miloco 桥接输出的 RTSP/HLS 地址"
            if not self._url else "已设置地址，点击「播放」查看画面")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setWordWrap(True)
        self._placeholder.setStyleSheet(
            f"color: {SiColors.TEXT_SECONDARY}; background: transparent; font-size: 10pt;")
        stage_lay.addWidget(self._placeholder)
        root.addWidget(self._stage, 1)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        tip = themed_label(
            "画面来自外部桥接服务，本项目不内置小米 P2P 协议",
            SiColors.TEXT_SECONDARY)
        row.addWidget(tip, 1)

        self._play_btn = QPushButton("播放")
        self._play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._play_btn.setStyleSheet(secondary_button_qss("6px 14px", 8, "9pt"))
        self._play_btn.clicked.connect(self.toggle)
        row.addWidget(self._play_btn)
        root.addLayout(row)

    def sizeHint(self) -> QSize:
        return QSize(520, 260)

    def url(self) -> str:
        return self._url

    def set_url(self, url: str) -> None:
        """更新地址；正在播放时切换到新地址。"""
        self._url = (url or "").strip()
        if self._playing:
            self.stop()
            if self._url:
                self.play()
        else:
            self._placeholder.setText(
                "未设置画面地址\n请在「设置地址」中填入 micam/Miloco 桥接输出的 RTSP/HLS 地址"
                if not self._url else "已设置地址，点击「播放」查看画面")
            self._placeholder.show()

    def toggle(self) -> None:
        if self._playing:
            self.stop()
        else:
            self.play()

    def play(self) -> None:
        if not self._url:
            self._show_error("请先设置 RTSP/HLS 地址")
            return
        if self._backend_error:
            self._show_error(self._backend_error)
            return
        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
            from PySide6.QtMultimediaWidgets import QVideoWidget
        except ImportError as exc:
            self._backend_error = f"当前 PySide6 缺少 QtMultimedia 组件：{exc}"
            self._show_error(self._backend_error)
            return

        if self._player is None:
            self._player = QMediaPlayer(self)
            self._video = QVideoWidget(self._stage)
            self._video.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
            self._stage.layout().addWidget(self._video)
            self._audio = QAudioOutput(self)
            self._audio.setVolume(0.0)
            self._player.setAudioOutput(self._audio)
            self._player.setVideoOutput(self._video)
            self._player.errorOccurred.connect(self._on_error)
        self._video.show()
        self._placeholder.hide()
        self._player.setSource(QUrl(self._url))
        self._player.play()
        self._playing = True
        self._play_btn.setText("停止")

    def stop(self) -> None:
        if self._player is not None:
            self._player.stop()
        if self._video is not None:
            self._video.hide()
        self._playing = False
        self._play_btn.setText("播放")
        self._placeholder.show()

    def hideEvent(self, event) -> None:  # noqa: N802
        # 详情抽屉关闭或工作台重建时释放流，避免后台一直拉流。
        # 应用退出时子控件可能先被销毁，需判活后再操作。
        import shiboken6

        if shiboken6.isValid(self):
            try:
                self.stop()
            except RuntimeError:
                pass
        super().hideEvent(event)

    def _on_error(self, error=None, message: str = "") -> None:
        text = (message or "").strip()
        if not text and error is not None:
            text = str(error)
        self._show_error(f"画面加载失败：{text or '请检查桥接地址或网络'}")

    def _show_error(self, text: str) -> None:
        self._placeholder.setText(text)
        self._placeholder.show()
