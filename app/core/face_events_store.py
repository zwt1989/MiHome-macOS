# SPDX-License-Identifier: GPL-3.0-or-later
# MiHome-macOS: 米家设备的 macOS 桌面控制端
# 基于 huanyuejue/MiHome-Windows (GPL-3.0-or-later) 移植
"""Frigate 人脸识别事件的本地持久化。

只保存识别结果文本（姓名、置信度、时间、摄像头名），不保存人脸图片、
米家凭据或 Frigate token。文件加入 .gitignore，不上传仓库。
"""

import time

from app.core import _json_store

_VERSION = 1
_FILENAME = "face_events.json"
_MAX_EVENTS = 200


def _empty() -> dict:
    return {
        "version": _VERSION,
        "enabled": True,
        "events": [],
    }


def _read_raw() -> dict:
    raw = _json_store.read_json(_json_store.data_file(_FILENAME), _empty())
    if raw.get("version") != _VERSION:
        return _empty()
    for key, value in _empty().items():
        raw.setdefault(key, value)
    if not isinstance(raw.get("events"), list):
        raw["events"] = []
    return raw


def _write_raw(raw: dict) -> None:
    _json_store.write_json(_json_store.data_file(_FILENAME), raw)


def get_enabled() -> bool:
    return bool(_read_raw()["enabled"])


def set_enabled(value: bool) -> None:
    raw = _read_raw()
    raw["enabled"] = bool(value)
    _write_raw(raw)


def add_event(event: dict) -> bool:
    """写入一条事件；返回 False 表示重复或字段不完整。"""
    camera = str(event.get("camera") or "").strip()
    person = str(event.get("person") or event.get("name") or "").strip()
    if not camera or not person:
        return False

    event_id = str(event.get("id") or "").strip()
    timestamp = float(event.get("timestamp") or time.time())
    if not event_id:
        event_id = f"{camera}:{person}:{int(timestamp)}"

    raw = _read_raw()
    for old in raw["events"]:
        if str(old.get("id")) == event_id:
            return False

    try:
        score = float(event.get("score") or 0.0)
    except (TypeError, ValueError):
        score = 0.0

    raw["events"].insert(0, {
        "id": event_id,
        "camera": camera,
        "person": person,
        "score": round(score, 3),
        "timestamp": timestamp,
        "snapshot": str(event.get("snapshot") or ""),
    })
    del raw["events"][_MAX_EVENTS:]
    _write_raw(raw)
    return True


def list_events(limit: int = 50) -> list[dict]:
    events = _read_raw()["events"]
    return list(events[:max(0, limit)])


def latest() -> dict | None:
    events = _read_raw()["events"]
    return events[0] if events else None


def clear() -> None:
    raw = _read_raw()
    raw["events"] = []
    _write_raw(raw)
