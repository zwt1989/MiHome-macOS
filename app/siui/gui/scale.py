"""缩放系数工具。

Windows 上通过系统 API 读取 DPI；macOS 由 Qt 自己处理 HiDPI，
这里不改写 QT_SCALE_FACTOR，避免覆盖 run.py 中按用户设置算出的缩放。
"""

import os
import sys


def get_windows_scaling_factor() -> float:
    """返回系统缩放比例；非 Windows 返回 1（仅作兼容旧调用方）。"""
    if sys.platform != "win32":
        return 1.0
    try:
        import ctypes

        user32 = ctypes.windll.user32
        user32.SetProcessDPIAware()
        return user32.GetDpiForSystem() / 96.0
    except Exception:
        return 1.0


def reload_scale_factor() -> None:
    """兼容旧调用点；macOS 上不写环境变量。"""
    if sys.platform == "win32":
        set_scale_factor(get_windows_scaling_factor(), identity="Windows API")


def set_scale_factor(factor: float, identity: str = "External calls") -> None:
    """显式设置 QT_SCALE_FACTOR（仅 Windows 旧调用路径使用）。"""
    os.environ["QT_SCALE_FACTOR"] = str(factor)
