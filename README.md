# 叽哩吧啦扑克游戏

这是一个基于 `Flask + Socket.IO + SQLite` 的实时多人扑克原型项目，当前状态适合开发交接、继续修复和迭代，不适合当作已经完成的正式产品来看。

## 1. 项目现状

- 后端主入口是 `backend/1.py`。
- 启动成功后，访问地址是 [http://127.0.0.1:5000/](http://127.0.0.1:5000/)。
- 当前有效前端以 [frontend/test.html](/Users/mu/CodexProjects/brother/poker-flask/poker-flask/frontend/test.html) 的单页版本为主。
- [frontend/test.js](/Users/mu/CodexProjects/brother/poker-flask/poker-flask/frontend/test.js) 更像拆页版本草稿，它依赖仓库中不存在的 `lobby.html`、`room.html`、`card.html`，暂不作为主运行路径。
- 数据库文件是 `players.db`，当前只持久化玩家基础信息。

## 2. 目录结构

```text
poker-flask/
├── backend/
│   ├── 1.py
│   ├── card.py
│   ├── database.py
│   ├── game_manager.py
│   ├── log.py
│   ├── player.py
│   ├── room_manager.py
│   └── test.py
├── frontend/
│   ├── test.html
│   └── test.js
└── players.db
```

## 3. 技术栈

- 后端框架：Flask
- 实时通信：Flask-SocketIO / Socket.IO
- 数据存储：SQLite
- 前端：原生 HTML + CSS + JavaScript
- 前端 CDN 依赖：Bootstrap 5、jQuery、Font Awesome、Socket.IO Client

## 4. 运行环境与启动方式

### 4.1 最小依赖安装

当前仓库没有 `requirements.txt`，需要手动安装最小依赖。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install flask flask-socketio
```

说明：

- 上面的激活命令适用于 macOS / Linux。
- 仓库里已经提交了一个 `.venv`，但它是 Windows 风格环境，`pyvenv.cfg` 指向的是 `E:\office software\Python`，不要直接复用。

### 4.2 推荐启动命令

请在仓库根目录执行，避免 `players.db` 相对路径跑偏：

```bash
python3 backend/1.py
```

启动后在浏览器打开：

```text
http://127.0.0.1:5000/
```

## 5. 本地联机测试最短路径

### 5.1 单人验证

1. 在仓库根目录执行 `python3 backend/1.py`
2. 浏览器访问 `http://127.0.0.1:5000/`
3. 修改昵称
4. 创建房间
5. 在房间中切换准备状态

### 5.2 双人联机验证

1. 启动后用普通浏览器窗口打开 `http://127.0.0.1:5000/`
2. 再用无痕窗口，或另一款浏览器，再打开一次同一地址
3. 两边分别设置不同昵称
4. 玩家 A 创建房间
5. 玩家 B 加入房间
6. 两名玩家都点击准备
7. 房主点击开始游戏
8. 测试出牌、过牌、聊天、离开房间

说明：

- 前端使用 `localStorage` 保存 `player_id` 和 `player_name`。
- 如果你只是在同一个浏览器配置里开多个普通标签页，它们会共享本地存储，可能被识别成同一个玩家。
- 因此本地双开时，优先使用“普通窗口 + 无痕窗口”或“两种不同浏览器”。

## 6. 我验证过的事实

- `backend/1.py`、`backend/player.py`、`backend/card.py`、`backend/room_manager.py`、`backend/database.py`、`backend/log.py`、`backend/game_manager.py` 的 Python 语法已通过 `py_compile` 检查。
- `players.db` 文件存在。
- `players` 表结构已确认如下：

```sql
CREATE TABLE players (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    score INTEGER NOT NULL DEFAULT (0)
);
```

- 当前目录不是 Git 仓库，因此本 README 不包含 Git 分支、提交或 PR 工作流。

## 7. 核心模块说明

### 7.1 后端

- [backend/1.py](/Users/mu/CodexProjects/brother/poker-flask/poker-flask/backend/1.py)
  Flask 路由入口、Socket.IO 事件注册、在线玩家管理、房间广播、游戏流程调度。

- [backend/room_manager.py](/Users/mu/CodexProjects/brother/poker-flask/poker-flask/backend/room_manager.py)
  房间对象定义和全局房间列表 `rooms`。

- [backend/game_manager.py](/Users/mu/CodexProjects/brother/poker-flask/poker-flask/backend/game_manager.py)
  一局游戏的状态管理，包括发牌、出牌、过牌、小轮结算、补牌。

- [backend/card.py](/Users/mu/CodexProjects/brother/poker-flask/poker-flask/backend/card.py)
  扑克牌对象、牌堆、牌型识别、组合大小比较规则。

- [backend/player.py](/Users/mu/CodexProjects/brother/poker-flask/poker-flask/backend/player.py)
  玩家状态模型，包括昵称、准备状态、手牌、战利品、分数等。

- [backend/database.py](/Users/mu/CodexProjects/brother/poker-flask/poker-flask/backend/database.py)
  SQLite 的简易封装，负责连接、查询、插入、更新、删除。

- [backend/log.py](/Users/mu/CodexProjects/brother/poker-flask/poker-flask/backend/log.py)
  控制台日志输出工具。

### 7.2 前端

- [frontend/test.html](/Users/mu/CodexProjects/brother/poker-flask/poker-flask/frontend/test.html)
  当前主运行页面，采用单页切换方式，包含大厅、房间、对局三个视图。

- [frontend/test.js](/Users/mu/CodexProjects/brother/poker-flask/poker-flask/frontend/test.js)
  一套未完全落地的拆页版脚本，保留了较完整的事件处理思路，但依赖的页面文件不在仓库里。

## 8. 页面与数据流

### 8.1 页面关系

- 大厅视图：展示房间列表、个人信息、系统消息。
- 房间视图：展示房间成员、准备状态、聊天区、开始按钮。
- 游戏视图：展示手牌、出牌区、系统消息、回合操作按钮。

### 8.2 简化流程

```mermaid
flowchart TD
    A["客户端 connect"] --> B["获取大厅房间"]
    B --> C["创建房间 / 加入房间"]
    C --> D["房间内准备"]
    D --> E["房主开始游戏"]
    E --> F["发牌并广播先手"]
    F --> G["回合制出牌 / 过牌"]
    G --> H["连续过牌触发小轮结算"]
    H --> I["按需补牌"]
    I --> J["继续下一轮"]
    J --> K["游戏结束"]
    K --> L["房间状态回到 waiting"]
```

### 8.3 实际数据流概览

1. 客户端连接时通过 query 传入 `player_id` 和 `player_name`
2. 服务端把连接记录到 `online_players`
3. 大厅请求 `get_rooms`，服务端广播 `render_rooms`
4. 玩家创建或加入房间后，房间内通过 `room_update` 同步成员状态
5. 房主发起 `start_game` 后，服务端给每个玩家单独下发 `game_start`
6. 对局中通过 `play_cards` / `pass_turn` 驱动回合推进
7. 小轮结束后触发结算和补牌
8. 对局结束后，房间回到 `waiting`，玩家准备状态被重置

## 9. 主要 Socket.IO 事件

### 9.1 大厅相关

| 事件名 | 谁发起 | 作用 | 关键字段 |
| --- | --- | --- | --- |
| `connect` | 客户端建立连接 | 注册在线玩家并下发房间列表 | `player_id`, `player_name` |
| `get_rooms` | 客户端 | 请求大厅房间列表 | 无 |
| `render_rooms` | 服务端广播 | 返回当前可加入房间 | `rooms` |
| `create_room` | 客户端 | 创建新房间 | `name`, `max_players` |
| `join_room` | 客户端 | 加入目标房间 | `room_id` |

### 9.2 房间相关

| 事件名 | 谁发起 | 作用 | 关键字段 |
| --- | --- | --- | --- |
| `get_room_info` | 客户端 | 拉取房间详情 | `room_id` |
| `room_update` | 服务端广播 | 同步房间成员、房主、准备状态 | `room_id`, `players`, `owner_id`, `status` |
| `toggle_ready` | 客户端 | 切换准备状态 | 无 |
| `start_game` | 房主客户端 | 校验并开局 | 无 |
| `send_chat` | 客户端 | 房间聊天 | `message` |
| `leave_room` | 客户端 | 主动离开房间 | 无 |

### 9.3 对局相关

| 事件名 | 谁发起 | 作用 | 关键字段 |
| --- | --- | --- | --- |
| `game_start` | 服务端 | 给每位玩家发初始手牌与先手信息 | `hand`, `first_player`, `room` |
| `play_cards` | 当前回合客户端 | 发起出牌 | `index`, `form` |
| `pass_turn` | 当前回合客户端 | 发起过牌 | 无 |
| `turn_changed` | 服务端广播 | 切换到下一位玩家 | `next_player` |
| `round_end` | 服务端广播 | 当前小轮结束 | `winner`, `loot`, `round_cards` |
| `draw_cards` | 服务端单发 | 给指定玩家补牌 | `cards` |
| `new_round` | 服务端广播 | 通知新一轮开始 | `first_player` |
| `game_over` | 服务端广播 | 通知牌局结束 | `winner` |

## 10. 当前实现的核心规则

- 每局开始时，每名玩家获得 7 张手牌。
- 游戏人数下限是 2 人。
- 当前实现支持的主要牌型有：
  - 单张
  - 对子
  - 三张
  - 炸弹
  - 叽哩吧啦
- 大小王会作为特殊牌参与组合判定。
- 当前回合玩家可以出牌或过牌。
- 当连续过牌次数达到阈值时，会触发当前小轮结算。
- 小轮结算后，赢家获得当前轮累计的战利品张数。
- 若玩家手牌不足 7 张且牌库还有牌，会自动补到 7 张。
- 若牌库为空，则不再补牌。

## 11. 数据模型

### 11.1 Player

当前关键字段：

- `id`
- `name`
- `ready`
- `hand`
- `loot`
- `score`

### 11.2 Room

当前关键字段：

- `players`
- `owner`
- `game_state`
- `game`
- `max_players`
- `name`

### 11.3 Game

当前关键字段：

- `deck`
- `current_player`
- `last_play`
- `round_cards`
- `pass_count`

## 12. 数据存储

- 当前数据库文件为 `players.db`
- 当前只持久化玩家 `id / name / score`
- 房间状态保存在内存中
- 牌局状态保存在内存中
- 服务重启后，正在进行的房间和对局不会恢复

## 13. 已知问题

以下内容只记录已经从代码中确认的问题。

1. `Room.id` 是动态属性，每次访问都可能重新生成房间号，房间标识不稳定。
2. `Room.__init__` 已经把房间加入 `rooms`，而 `create_room` 里又执行了一次 `rooms.append(room)`，存在重复房间风险。
3. 出牌后手牌可能被移除两次：`Game.update_last_play()` 和 `handle_play_cards()` 都在删牌。
4. `check_round_end()` 会清空 `last_play` 和 `round_cards`，但事件处理器后续还继续读取它们。
5. `game.end_game()` 在事件处理器里被调用，但 `Game` 类里没有这个方法。
6. 前端存在两套实现：`test.html` 单页版和 `test.js` 多页版，当前仓库结构不一致。
7. `frontend/test.js` 中的 `updateGameInfo()` 仍是预留接口，`backend/room_manager.py` 中的 `Room.player_left()` 也尚未实现，部分 UI 提示仍停留在占位状态。

## 14. 推荐优先修复顺序

1. 固定房间 ID 生命周期
2. 清理重复加房间与双重删牌
3. 补齐游戏结束结算方法
4. 统一前端为单页或多页之一
5. 增加 `requirements.txt` 与基础测试

## 15. 对接建议

如果你准备继续维护这个项目，建议按下面的顺序接手：

1. 先把房间 ID、出牌删牌、游戏结束这三处关键逻辑修稳
2. 再决定前端保留单页架构还是拆页架构
3. 最后补齐依赖清单、自动化测试和基础文档

这样能先解决“运行时会出错”的问题，再处理“结构是否优雅”的问题。
