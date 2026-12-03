# SPDX-License-Identifier: GPL-3.0-or-later
# MiHome-macOS: 米家设备的 macOS 桌面控制端
"""本机语音播报：调用 macOS 自带的 say，不依赖米家云端。

人脸识别问候只在本机播放，不上传任何文本到第三方服务；say 以独立
进程异步朗读，不阻塞 Qt 主线程。
"""

import logging
import shutil
import subprocess

logger = logging.getLogger(__name__)

_VOICE = "Tingting"  # 普通话女声；未安装时 say 会回退到系统默认


def speak(text: str) -> bool:
    """异步播报 text，返回是否成功拉起 say 进程。"""
    text = str(text or "").strip()
    if not text:
        return False
    if shutil.which("say") is None:
        logger.warning("本机语音播报不可用：未找到 say 命令")
        return False
    try:
        # 用参数列表而非 shell 字符串，避免姓名里的特殊字符被解释
        subprocess.Popen(
            ["say", "-v", _VOICE, text],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except (OSError, ValueError) as exc:
        logger.warning("本机语音播报失败: %s", exc)
        return False
