# SPDX-License-Identifier: GPL-3.0-or-later
# MiHome-macOS: 米家设备的 macOS 桌面控制端
# 基于 huanyuejue/MiHome-Windows (GPL-3.0-or-later) 移植
"""摄像头扩展配置的本地持久化。

摄像头实时画面不由 mijiaAPI 提供：本项目只消费用户自行部署的
micam/Miloco 桥接输出的 RTSP/HLS 地址，因此每个 did 的流地址单独存
放在 camera.json，不污染设备列表缓存。

同时保存「新消息弱提醒」的开关与去抖状态。上游 check_new_msg 只返回
布尔值且不携带消息内容，首次观察只记基线不弹通知，避免刚启动就误报。
"""

import time

from app.core import _json_store

_VERSION = 1
_FILENAME = "camera.json"

_ALLOWED_PREFIXES = ("rtsp://", "rtsps://", "http://", "https://")
# check_new_msg 恒为 True 时最多每 6 小时提醒一次
_NOTIFY_COOLDOWN = 6 * 60 * 60


def _empty() -> dict:
    return {
        "version": _VERSION,
        "streams": {},
        "notify_enabled": True,
        "last_new": None,
        "last_notify_ts": 0.0,
    }


def _read_raw() -> dict:
    raw = _json_store.read_json(_json_store.data_file(_FILENAME), _empty())
    if raw.get("version") != _VERSION:
        return _empty()
    for key, value in _empty().items():
        raw.setdefault(key, value)
    if not isinstance(raw.get("streams"), dict):
        raw["streams"] = {}
    return raw


def _write_raw(raw: dict) -> None:
    _json_store.write_json(_json_store.data_file(_FILENAME), raw)


def get_stream_url(did: str) -> str:
    return str(_read_raw()["streams"].get(did, "") or "")


def set_stream_url(did: str, url: str) -> None:
    """保存流地址；空串表示删除。非法协议直接拒绝。"""
    text = (url or "").strip()
    if text and not text.lower().startswith(_ALLOWED_PREFIXES):
        raise ValueError("仅支持 rtsp://、rtsps://、http:// 或 https:// 地址")
    raw = _read_raw()
    if text:
        raw["streams"][did] = text
    else:
        raw["streams"].pop(did, None)
    _write_raw(raw)


def all_streams() -> dict[str, str]:
    return {str(k): str(v) for k, v in _read_raw()["streams"].items()}


def get_notify_enabled() -> bool:
    return bool(_read_raw()["notify_enabled"])


def set_notify_enabled(value: bool) -> None:
    raw = _read_raw()
    raw["notify_enabled"] = bool(value)
    _write_raw(raw)


def update_message_state(is_new: bool) -> bool:
    """记录本轮消息状态，返回是否应该弹一次弱提醒。"""
    raw = _read_raw()
    if not raw["notify_enabled"]:
        return False

    now = time.time()
    previous = raw.get("last_new")
    last_ts = float(raw.get("last_notify_ts") or 0.0)
    should_notify = bool(is_new) and (
        (previous is True and now - last_ts >= _NOTIFY_COOLDOWN)
        or (previous is False)
    )
    if should_notify:
        raw["last_notify_ts"] = now
    raw["last_new"] = bool(is_new)
    _write_raw(raw)
    return should_notify
