# MiHome-macOS

米家设备的 macOS 桌面控制端。基于 [mijiaAPI](https://github.com/Do1e/mijia-api) 构建图形界面，扫码登录后即可在本地窗口查看、控制家里的米家设备。

本项目是 [huanyuejue/MiHome-Windows](https://github.com/huanyuejue/MiHome-Windows)（GPL-3.0-or-later）的 macOS 移植版，沿用其 UI / Core 分层与本地缓存设计，并针对 macOS 调整了菜单栏托盘、应用菜单、字体、数据目录、开机自启动与打包方式。

> 当前仍是早期版本，设备功能覆盖依赖社区适配。基础流程（扫码登录、设备列表、开关/属性/动作、场景、菜单栏快捷控制、桌面挂件、小爱语音）已可用。

## 功能

- 米家 APP 扫码登录，凭据与 mijiaAPI CLI 共用：`~/.config/mijia-api/auth.json`
- 按家庭、房间分组展示设备，支持在线状态、自定义名称、卡片外显温湿度/功率
- 根据设备 spec 自动生成控件：布尔属性→开关、数值属性→滑块、枚举属性→下拉框；动作渲染为按钮
- 手动场景一键执行、定时开关、桌面挂件、多键面板虚拟子设备
- 菜单栏图标：点击展开快捷控制面板；右键菜单提供主窗口、托盘管理、挂件、定时任务、设置、退出
- macOS 原生应用菜单：关于 / 偏好设置 / 隐藏 / 退出
- 深/浅/跟随系统主题、自定义主题色与菜单栏图标配色
- 小爱语音文字指令、GitHub Releases 更新检查（可用 `MIHOME_UPDATE_REPO=owner/repo` 指向自己的 fork）
- 界面缩放 50%–200%（需在设置后重启应用）
- 摄像头/可视门铃：可配置外部桥接输出的 RTSP/HLS 地址，在设备详情里直接查看画面；云端「有新消息」时显示原生弱提醒

## 摄像头画面与新消息

`mijiaAPI` 不提供摄像头取流或消息内容接口：`start-p2p-stream` 动作只返回成功码，不返回视频数据；`check_new_msg` 只返回布尔值，不含设备 DID、事件类型或图片。小米 Miloco SDK 虽然能取流，但其许可证禁止用于开发 APP 且与本项目的 GPL 不兼容，因此**不能内置**。

本项目采用合规的「外部网关 + 应用只消费流」方案。最终验证通过的链路是 **go2rtc 的 `xiaomi://` 源直连摄像头**，不依赖 Miloco SDK，也不把任何凭据写进本仓库：

1. 在外部部署 [go2rtc](https://github.com/AlexxIT/go2rtc)，通过 WebUI 登录米家账号后，它会把 `V1:` token 保存在自己的配置目录；本项目不读取、不保存该 token。
2. 在 go2rtc 的 `streams:` 中为每台设备配置 `xiaomi://<账号ID>:<区域>@<摄像头IP>?did=<设备DID>&model=<型号>`。旧型号可尝试追加 `&subtype=sd`。设备必须与 go2rtc 在同一局域网，UDP 需要放通。
3. 应用侧使用 go2rtc 的 HLS/fMP4 输出，格式是 `http://<go2rtc地址>/api/stream.m3u8?src=<流名>&mp4`。`&mp4` 必须保留：不加时 go2rtc 只输出 TS/H264，HEVC 摄像头会得到空播放列表。
4. 打开摄像头设备的详情面板 →「摄像头画面」→「设置地址」填入该 URL，再点「播放」。地址按设备 DID 保存在本机 `camera.json`，该文件已被 `.gitignore` 排除，不会上传。

如果 go2rtc 跑在 Docker Desktop 的 host 网络里，macOS 主机可能无法直接访问它的 1984 端口，可以用 socat 之类的 TCP 代理把端口转发到本机；这种情况下应用地址里的端口相应改为代理端口即可。

新消息弱提醒在「设置 → 应用功能 → 米家新消息提醒」开关（默认开启）：每 5 分钟检查一次云端布尔状态，首次观察只记基线；从「无」变「新」时弹一次原生通知，若状态一直为「新」则最多每 6 小时提醒一次。点击通知会尝试拉起 `mijia://`，未安装米家 APP 时退到 `https://home.mi.com/`。云端不提供具体内容，因此通知里只有通用文案。

### 人脸识别事件

应用可以订阅本机 [Frigate](https://github.com/blakeblackshear/frigate) 通过 MQTT 发布的人脸识别结果，在摄像头详情的「人脸识别」模块里显示人员、置信度和时间。

#### 服务拓扑

```text
摄像头 --UDP / xiaomi://--> go2rtc --RTSP / HLS--> MiHome（画面）
                              |
                              +--RTSP--> go2rtc-proxy --> Frigate --MQTT--> mosquitto --> MiHome（识别事件）
```

| 容器 | 作用 |
| --- | --- |
| `go2rtc` | 用 `xiaomi://` 源直连摄像头，输出 RTSP/HLS；设备需与它同局域网，UDP 放通 |
| `go2rtc-proxy` | socat TCP 转发，把 host 网络中的 go2rtc 端口暴露给其他容器和宿主机 |
| `mosquitto` | 本地 MQTT broker，Frigate 发布事件、MiHome 订阅 |
| `frigate` | 读取 RTSP，跟踪 `person`，开启 `face_recognition`，Web UI 管理人脸库 |

Miloco 与 micam 容器**不需要运行**：它们的许可证与本项目的 GPL 不兼容，且 `xiaomi://` 直连已覆盖取流。compose 中可用 `scale: 0` 禁用。

运行组合：

- 只看画面：`go2rtc` + `go2rtc-proxy`。
- 加上人脸识别：再启动 `mosquitto` + `frigate`。

#### Docker 部署示例（脱敏）

下面只给结构与占位符，请把 `<...>` 和环境变量替换为本机值；**不要**把米家 token、设备 DID、账号 ID/区域、摄像头或局域网 IP、Frigate 密码、MQTT 凭据写进仓库。

```yaml
services:
  go2rtc:
    container_name: go2rtc
    image: ghcr.io/alexxit/go2rtc:latest
    privileged: true          # 仅在需要 FFmpeg 硬件转码时使用
    restart: unless-stopped
    network_mode: host        # xiaomi/TUTK 需要局域网 UDP 可达
    environment:
      TZ: ${TZ:-Asia/Shanghai}
    volumes:
      - ./go2rtc:/config

  go2rtc-proxy:
    container_name: go2rtc-proxy
    image: alpine/socat:latest
    restart: unless-stopped
    entrypoint: ["/bin/sh"]
    command:
      - "-c"
      # Linux 上需加 extra_hosts: ["host.docker.internal:host-gateway"]
      - "socat TCP-LISTEN:1984,fork,reuseaddr TCP:host.docker.internal:1984 & exec socat TCP-LISTEN:8554,fork,reuseaddr TCP:host.docker.internal:8554"
    ports:
      - "1985:1984"
      - "8556:8554"

  mosquitto:
    container_name: mosquitto
    image: eclipse-mosquitto:2
    restart: unless-stopped
    ports:
      - "127.0.0.1:1883:1883"
    volumes:
      - ./mosquitto/config:/mosquitto/config:ro
      - ./mosquitto/data:/mosquitto/data

  frigate:
    container_name: frigate
    image: ghcr.io/blakeblackshear/frigate:0.18.3
    restart: unless-stopped
    shm_size: "512mb"
    ports:
      - "5001:5000"           # macOS 上 5000 常被 AirPlay 占用
    volumes:
      - ./frigate/config:/config
      - ./frigate/storage:/media/frigate
      - type: tmpfs
        target: /tmp/cache
        tmpfs:
          size: 512000000
    environment:
      TZ: ${TZ:-Asia/Shanghai}
    depends_on:
      - mosquitto
      - go2rtc-proxy
```

`frigate/config/config.yml` 关键项（`camera2` 仅作示例名）：

```yaml
mqtt:
  enabled: true
  host: mosquitto
  port: 1883
  topic_prefix: frigate

objects:
  track:
    - person

face_recognition:
  enabled: true

cameras:
  camera2:
    enabled: true
    ffmpeg:
      inputs:
        - path: rtsp://go2rtc-proxy:8554/camera
          roles: [detect, record]
    detect:
      width: 640
      height: 360
      fps: 5

version: 0.18-0
```

`mosquitto/config/mosquitto.conf` 最小配置：

```conf
listener 1883 0.0.0.0
allow_anonymous true
persistence true
persistence_location /mosquitto/data/
```

> 若 MQTT 只在本机使用，建议改为 `listener 1883 127.0.0.1` 并设置用户名密码，避免暴露到局域网。

#### 查看识别结果

- Frigate Web UI：`http://<局域网地址>:5001`。在 `Faces` 管理人脸库，在 `Events` 查看识别记录（人名在 `sub_label`），`Review` 查看录像片段。
- MiHome：摄像头详情 →「人脸识别」模块，显示最近识别的人员、置信度、摄像头与时间。
- MQTT 主题：`frigate/events`、`frigate/tracked_object_update`；`type=face` 的更新事件带 `name`、`score`、`camera`、`timestamp`。
- 如果已上传人脸但 `Events` 仍为空，检查画面里是否有 `person` 检测框、人脸大小和光线；可先把 `recognition_threshold` 从 `0.9` 调到约 `0.8`。

#### 应用侧配置

- MQTT broker 地址与端口可通过环境变量 `FRIGATE_MQTT_HOST`、`FRIGATE_MQTT_PORT` 覆盖，默认 `127.0.0.1:1883`
- 订阅主题：`frigate/events` 与 `frigate/tracked_object_update`；除人脸识别外，也会把 `teddy bear` 检测作为「玩偶熊」播报（在 `app/core/frigate_client.py` 的 `_OBJECT_NAMES` 中映射，可按需增删）
- Frigate 的 Faces 页面只支持识别人脸，不能上传玩偶照片做对比；玩偶走物体检测事件，不需要上传照片
- 开关位置：「设置 → 应用功能 → 人脸识别事件」
- 识别到人脸时，优先让在线小爱音箱朗读「姓名你好」（`play-text`，不支持时回退 `execute-text-directive`）；云端动作失败或没有在线音箱时，自动改用本机 macOS 语音（`say`，普通话女声 Tingting）。本机播报不上传任何文本到第三方
- 事件保存在本机 `face_events.json` 并已加入 `.gitignore`
- 应用只保存识别文本，不保存人脸图片、Frigate token 或 MQTT 凭据
- 节流开关与间隔在「设置 → 应用功能 → 语音播报节流」调整（默认开启 30 秒）；关闭后每次识别都会通知并播报，开启时同一人在间隔内只触发一次

## 运行

需要 macOS 11+、Python 3.10+。

```bash
./start_mac.sh
```

脚本会创建 `.venv`、安装依赖并启动 `run.py`。也可以手动执行：

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/python run.py
```

首次启动会弹出扫码窗口；凭据长期复用，失效后重新扫码即可。

## 构建 .app

使用 Nuitka 生成 `dist/MiHome-macOS.app`：

```bash
./build_mac.sh
```

脚本会从 `app/ui/icon.png` 临时生成 `app/ui/icon.icns`，再调用 Nuitka 的 `--macos-create-app-bundle`。如需签名/公证，在 Nuitka 命令后追加 `--macos-sign-identity` 等参数，或构建后用 `codesign` / `xcrun notarytool` 处理。

## 数据存储

| 内容 | 路径 |
| --- | --- |
| 设置、托盘/挂件配置、设备缓存、日志 | `~/Library/Application Support/MiHome-macOS/` |
| 米家登录凭据 | `~/.config/mijia-api/auth.json` |
| 开机自启动配置 | `~/Library/LaunchAgents/com.mihome.macos.plist` |

源码模式默认把配置写在项目根目录；可用 `MIHOME_DATA_DIR` 覆盖数据目录（测试时需要指向临时目录以免污染真实配置）。

开机自启动仅对构建版 `.app` 可用，通过 launchd LaunchAgent 实现；开发模式不提供（避免把 venv 里的 Python 进程注册为自启动项）。

## 与 Windows 版的差异

- 菜单栏图标替代任务栏托盘：单击立即展开快捷面板，不再用单击延迟模拟双击；双击打开主窗口改为右键菜单「显示主窗口」
- 保留 macOS 原生标题栏与红黄绿按钮，隐藏自绘标题栏；关闭窗口默认隐藏到菜单栏，退出请用应用菜单或菜单栏右键菜单
- 快捷面板从屏幕顶部菜单栏下方展开，Windows 版从右下角展开
- 系统字体使用苹方（PingFang SC），不叠加 Windows 版的 1.25 倍基准缩放
- 桌面挂件不调用 Windows `SetWindowPos`；置顶由 Qt 窗口标志处理
- 开机自启动从注册表 HKCU Run 改为 launchd LaunchAgent
- 数据目录从 `%LOCALAPPDATA%` 改为 `~/Library/Application Support/`

## 无障碍

沿用上游的 `app/ui/a11y.py` 桥接层，补充可访问名称、焦点策略与键盘入口：Tab/Shift+Tab 移动焦点、Enter 打开详情或执行场景、Space 切电源、方向键调滑块、F5 刷新、Alt+S 打开设置等。macOS VoiceOver 通过 Qt 的 NSAccessibility 桥接读取这些名称。

## 目录结构

```text
app/
  core/        mijiaAPI 适配层、任务队列、数据模型、JSON 持久化、定时与更新检查
  ui/          主窗口、设备卡片/详情、设置、托盘快捷窗口、桌面挂件、主题
  siui/        内置 SiliconUI 组件
run.py         macOS 入口（单实例、应用菜单、主题初始化）
start_mac.sh   源码运行脚本
build_mac.sh   Nuitka .app 构建脚本
tests/         上游回归测试
```

## 许可与致谢

Copyright (C) 2026 MiHome-Windows contributors。本项目遵循 [GPL-3.0-or-later](LICENSE)，macOS 移植部分同样以该许可发布。感谢 [huanyuejue/MiHome-Windows](https://github.com/huanyuejue/MiHome-Windows) 与 [Do1e/mijia-api](https://github.com/Do1e/mijia-api)。
