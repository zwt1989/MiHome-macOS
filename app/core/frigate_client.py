# SPDX-License-Identifier: GPL-3.0-or-later
# MiHome-macOS: 米家设备的 macOS 桌面控制端
# 基于 huanyuejue/MiHome-Windows (GPL-3.0-or-later) 移植
"""Frigate 人脸识别事件桥接。

通过本地 MQTT 订阅 Frigate 的识别结果，不连接米家云、不读取人脸库，
也不在本应用保存任何人脸图片。paho 的回调线程只做解析，结果通过 Qt
Signal 传回主线程。
"""

import json
import os
import uuid

from PySide6.QtCore import QObject, Signal

from app.core import face_events_store

_TOPIC_EVENTS = "frigate/events"
_TOPIC_TRACKED = "frigate/tracked_object_update"

# Frigate 物体标签 -> 播报名称；只接入需要问候的物体，避免所有检测都播报
_OBJECT_NAMES = {
    "teddy bear": "玩偶熊",
}


class FrigateBridge(QObject):
    """订阅 Frigate MQTT 事件并抛出识别信号。"""

    face_detected = Signal(dict)
    object_detected = Signal(dict)
    status_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._client = None
        self._host = os.environ.get("FRIGATE_MQTT_HOST", "127.0.0.1")
        self._port = int(os.environ.get("FRIGATE_MQTT_PORT", "1883"))

    def start(self) -> None:
        if self._client is not None:
            return
        import paho.mqtt.client as mqtt

        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"mihome-macos-{uuid.uuid4().hex[:8]}",
        )
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        self._client = client
        self.status_changed.emit("connecting")
        try:
            client.connect(self._host, self._port, keepalive=30)
            client.loop_start()
        except Exception as exc:
            self.status_changed.emit(f"error: {exc}")
            self._client = None

    def stop(self) -> None:
        if self._client is None:
            return
        try:
            self._client.loop_stop()
            self._client.disconnect()
        except Exception:
            pass
        self._client = None
        self.status_changed.emit("stopped")

    # ---------- paho 回调 ----------

    def _on_connect(self, client, userdata, flags, reason_code, properties=None) -> None:
        if getattr(reason_code, "is_failure", False):
            self.status_changed.emit(f"failed: {reason_code}")
            return
        client.subscribe(_TOPIC_EVENTS)
        client.subscribe(_TOPIC_TRACKED)
        self.status_changed.emit("connected")

    def _on_disconnect(self, client, userdata, flags, reason_code, properties=None) -> None:
        self.status_changed.emit(f"disconnected: {reason_code}")

    def _on_message(self, client, userdata, message) -> None:
        if not face_events_store.get_enabled():
            return
        try:
            payload = json.loads(message.payload.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return

        event = None
        if message.topic.endswith("tracked_object_update"):
            event = self._from_tracked(payload)
        elif message.topic.endswith("/events"):
            event = self._from_event(payload)
            if event is None:
                event = self._from_object_event(payload)
        if event is None:
            return

        # 持久化负责去重；写入成功才通知 UI，避免重复 Toast
        if face_events_store.add_event(event):
            if event.get("kind") == "object":
                self.object_detected.emit(event)
            else:
                self.face_detected.emit(event)

    @staticmethod
    def _from_tracked(payload: dict) -> dict | None:
        if not isinstance(payload, dict) or payload.get("type") != "face":
            return None
        name = str(payload.get("name") or "").strip()
        if not name:
            return None
        return {
            "id": str(payload.get("id") or ""),
            "camera": str(payload.get("camera") or "camera"),
            "person": name,
            "score": payload.get("score") or 0.0,
            "timestamp": payload.get("timestamp") or 0.0,
            "snapshot": "",
        }

    @staticmethod
    def _from_event(payload: dict) -> dict | None:
        if not isinstance(payload, dict) or payload.get("type") == "end":
            return None
        after = payload.get("after") or {}
        if not isinstance(after, dict):
            return None
        if after.get("label") != "person":
            return None
        # Frigate 0.18 的 sub_label 是 [姓名, 置信度]；旧版本可能只是字符串
        raw_label = after.get("sub_label")
        if isinstance(raw_label, (list, tuple)):
            name = str(raw_label[0] if raw_label else "").strip()
        else:
            name = str(raw_label or "").strip()
        if not name:
            return None
        event_id = str(after.get("id") or "")
        score = after.get("sub_label_score") or 0.0
        if not score and isinstance(raw_label, (list, tuple)) and len(raw_label) > 1:
            score = raw_label[1]
        return {
            # 与 tracked_object_update 共用 track id，避免同一个人入库两次
            "id": event_id,
            "camera": str(after.get("camera") or "camera"),
            "person": name,
            "score": score,
            "timestamp": after.get("frame_time") or 0.0,
            "snapshot": f"/api/events/{event_id}/snapshot.jpg" if event_id else "",
        }

    @staticmethod
    def _from_object_event(payload: dict) -> dict | None:
        if not isinstance(payload, dict) or payload.get("type") == "end":
            return None
        after = payload.get("after") or {}
        if not isinstance(after, dict):
            return None
        label = str(after.get("label") or "").strip()
        name = _OBJECT_NAMES.get(label)
        if not name:
            return None
        event_id = str(after.get("id") or "")
        return {
            "id": f"object:{event_id}" if event_id else "",
            "camera": str(after.get("camera") or "camera"),
            "person": name,
            "score": after.get("score") or 0.0,
            "timestamp": after.get("frame_time") or 0.0,
            "snapshot": f"/api/events/{event_id}/snapshot.jpg" if event_id else "",
            "kind": "object",
        }
