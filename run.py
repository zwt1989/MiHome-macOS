# SPDX-License-Identifier: GPL-3.0-or-later
# MiHome-macOS: 米家设备的 macOS 桌面控制端
# 基于 huanyuejue/MiHome-Windows (GPL-3.0-or-later) 移植
"""程序入口。

用法: ./start_mac.sh 或 .venv/bin/python run.py
"""

import os
import sys
import tempfile

from PySide6.QtCore import QLockFile, QTimer, Qt
from PySide6.QtGui import QFont
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from app import __version__
from app.ui.main_window import MainWindow

_SERVER_NAME = "MiHome-macOS"
_LOCK_NAME = "MiHome-macOS.lock"


def _apply_ui_scale_env() -> None:
    """按用户设置写入 QT_SCALE_FACTOR；必须在 QApplication 创建前调用。

    macOS 的 Retina 缩放由 Qt 自动处理，这里不再叠加 Windows 版的 1.25
    基准倍率，只应用用户在设置页调整的乘数。
    """
    from app.core.settings_store import get_ui_scale

    os.environ["QT_SCALE_FACTOR"] = f"{get_ui_scale():g}"


def _enable_qt_accessibility() -> None:
    """让 Qt 的无障碍树始终就绪，VoiceOver 等辅助技术可随时接入。"""
    os.environ.setdefault("QT_ACCESSIBILITY", "1")


def _install_qt_translator(app) -> None:
    """加载 Qt 自带控件的中文翻译，兼容源码与打包两种布局。"""
    from pathlib import Path

    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator

    name = f"qtbase_{QLocale.system().name()}.qm"
    candidates: list[Path] = []

    try:
        candidates.append(
            Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)) / name)
    except Exception:
        pass

    exe_dir = Path(sys.executable).parent
    candidates.extend((
        exe_dir / "translations" / name,
        exe_dir / "PySide6" / "translations" / name,
        exe_dir / "Contents" / "Resources" / "translations" / name,
    ))
    for path in candidates:
        if not path.is_file():
            continue
        translator = QTranslator(app)
        if translator.load(str(path)):
            app.installTranslator(translator)
            app._qt_translator = translator  # type: ignore[attr-defined]
            return


def _install_mac_app_menu(app: QApplication, window: MainWindow) -> None:
    """补齐 macOS 应用菜单：关于 / 偏好设置 / 隐藏 / 退出。

    Qt 在 macOS 上会把标题与 applicationName 一致的菜单合并进屏幕左上角
    的原生应用菜单，因此主窗口隐藏到菜单栏后这些入口仍然可用。
    """
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QMenu, QMenuBar

    menu_bar = QMenuBar(None)
    app_menu = menu_bar.addAction(app.applicationName())
    menu = QMenu(app.applicationName(), menu_bar)
    app_menu.setMenu(menu)

    act_about = QAction("关于 MiHome-macOS", menu)
    act_about.triggered.connect(window.show_about)
    menu.addAction(act_about)

    act_preferences = QAction("偏好设置…", menu)
    act_preferences.triggered.connect(window.show_settings)
    menu.addAction(act_preferences)

    act_hide = QAction("隐藏 MiHome-macOS", menu)
    act_hide.triggered.connect(window.hide)
    menu.addAction(act_hide)

    menu.addSeparator()

    def quit_app() -> None:
        tray = getattr(window, "_tray", None)
        if tray is not None:
            tray._quit()
            return
        window.request_force_quit()
        app.quit()

    act_quit = QAction("退出 MiHome-macOS", menu)
    act_quit.triggered.connect(quit_app)
    menu.addAction(act_quit)

    # 挂到 app 上保活：QMenuBar 没有父对象时会被 GC 回收
    app._mac_menu_bar = menu_bar  # type: ignore[attr-defined]


def main() -> int:
    from app import setup_logging

    setup_logging()
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    _apply_ui_scale_env()
    _enable_qt_accessibility()
    app = QApplication(sys.argv)

    # 无障碍桥接必须在任何控件创建之前安装（全局事件过滤器）。
    from app.ui.a11y import install_accessibility

    app._a11y_bridge = install_accessibility(app)  # type: ignore[attr-defined]

    _install_qt_translator(app)

    # 主题必须在创建任何控件之前生效：调色板决定全部内联样式的取值
    from app.core.settings_store import get_theme_mode
    from app.ui.theme_service import apply_theme

    apply_theme(get_theme_mode())

    from app.ui.tooltip import TooltipController

    app._tooltip_controller = TooltipController(app)  # type: ignore[attr-defined]

    from app.ui.smooth_scroll import SmoothScrollFilter

    app._smooth_scroll = SmoothScrollFilter(app)  # type: ignore[attr-defined]

    # 单实例：仅允许一个进程，二次启动唤起已有窗口。
    server = None
    if os.environ.get("MIHOME_RESTARTED") != "1":
        lock_path = os.path.join(tempfile.gettempdir(), _LOCK_NAME)
        lock = QLockFile(lock_path)
        if not lock.tryLock(0):
            sock = QLocalSocket()
            sock.connectToServer(_SERVER_NAME)
            if sock.waitForConnected(400):
                try:
                    sock.write(b"show")
                    sock.waitForBytesWritten(300)
                except Exception:
                    pass
                try:
                    sock.disconnectFromServer()
                except Exception:
                    pass
                return 0
            # 连接失败视为残留锁/服务，强制清理后重试一次
            try:
                QLocalServer.removeServer(_SERVER_NAME)
            except Exception:
                pass
            try:
                lock.unlock()
            except Exception:
                pass
            if not lock.tryLock(0):
                return 0
        QLocalServer.removeServer(_SERVER_NAME)
        server = QLocalServer()
        try:
            server.listen(_SERVER_NAME)
        except Exception:
            pass
        app._single_instance_lock = lock  # type: ignore[attr-defined]
        app._single_instance_server = server  # type: ignore[attr-defined]

    # macOS 使用系统字体，优先抗锯齿
    font = QFont("PingFang SC", 9)
    font.setStyleStrategy(QFont.PreferAntialias)
    font.setHintingPreference(QFont.PreferNoHinting)
    app.setFont(font)
    app.setApplicationName("MiHome-macOS")
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)

    window = MainWindow()
    _install_mac_app_menu(app, window)

    def on_show_request() -> None:
        try:
            while server.hasPendingConnections():  # type: ignore[union-attr]
                s = server.nextPendingConnection()
                if s is not None:
                    try:
                        s.waitForReadyRead(30)
                    except Exception:
                        pass
                    s.deleteLater()
        except Exception:
            pass
        try:
            if window.isMinimized():
                window.showNormal()
            window.show()
            window.raise_()
            window.activateWindow()
        except Exception:
            pass

    try:
        server.newConnection.connect(on_show_request)  # type: ignore[union-attr]
    except Exception:
        pass

    from app.core.settings_store import get_minimize_to_tray, get_start_minimized

    start_hidden = get_start_minimized() and get_minimize_to_tray()
    if not start_hidden:
        window.show()
    window.start()
    if start_hidden:
        from app import trim_working_set

        QTimer.singleShot(500, trim_working_set)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
