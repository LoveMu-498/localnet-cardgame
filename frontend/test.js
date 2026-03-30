// ============================================================
// 常量定义
// ============================================================
const INFO = "[系统消息]";
const SEND = "[发送给服务器]";
const RECEIVE = "[客户端接收]";
const PLAYER = "[玩家交互]";
const ERROR = "[玩家操作][ERROR]";
const SUCCESS = "[玩家操作]";

// ============================================================
// 全局变量
// ============================================================
let socket = null;               // Socket.IO 连接对象
let isConnected = false;         // 当前连接状态

let myPlayerID = null;           // 本地玩家 ID（由 localStorage 或生成）
let myPlayerName = '';           // 本地玩家昵称（由 localStorage 或默认）

let currentRoom = null;          // 当前所在房间对象（Room 实例）
let rooms = [];                  // 大厅房间列表（Room 实例数组）

let selectedCards = [];          // 当前选中的卡牌对象数组
let selectedCardsInfo = [];      // 选中的卡牌信息（简化格式）
let hands = [];                  // 玩家手牌（Card 实例数组）

// 游戏中的全局状态（用于 card.html）
let gameFirstPlayer = null;      // 先手玩家信息
let gameRoomInfo = null;         // 房间信息

// ============================================================
// 工具函数
// ============================================================

/**
 * 控制台日志输出函数（带类型和路由标识）
 * @param {string} msg_type - 消息类型（如 INFO, SEND 等）
 * @param {string} msg - 日志内容
 * @param {string|null} route - 相关路由/事件名称，默认为 null
 * @returns {void}
 */
function log(msg_type, msg, route = null) {
    console.log(`${msg_type} ${msg} [路由] ${route}`);
}

/**
 * 向系统消息区添加一条消息（界面显示）
 * 非服务器相关，仅前端 UI 操作
 * @param {string} msg - 消息内容
 * @returns {void}
 */
function addSystemMsg(msg) {
    const $container = $("#system-messages");
    if (!$container.length) return;

    const now = new Date();
    const hours = now.getHours().toString().padStart(2, "0");
    const minutes = now.getMinutes().toString().padStart(2, "0");
    const timeStr = `[${hours}:${minutes}]`;

    const $message = $(`<li class="system-message-item"><span class="time">${timeStr}</span> ${escapeHtml(msg)}</li>`);
    $container.append($message);

    while ($container.children().length > 50) {
        $container.children().first().remove();
    }

    const $msgCount = $("#msg-count");
    if ($msgCount.length) {
        $msgCount.text($container.children().length);
    }

    // 自动滚动到底部
    const $scrollable = $container.parents().filter(function() {
        return $(this).css("overflow-y") === "auto" ||
               $(this).css("overflow-y") === "scroll" ||
               $(this).hasClass("card-body");
    }).first();

    if ($scrollable.length) {
        setTimeout(() => $scrollable.scrollTop($scrollable[0].scrollHeight), 10);
    }
}

/**
 * 简单防 XSS 的转义函数
 * 非服务器相关
 * @param {string} str - 原始字符串
 * @returns {string} 转义后的字符串
 */
function escapeHtml(str) {
    if (!str) return "";
    return str.replace(/[&<>]/g, function(m) {
        if (m === "&") return "&amp;";
        if (m === "<") return "&lt;";
        if (m === ">") return "&gt;";
        return m;
    });
}

/**
 * 生成唯一玩家 ID
 * 非服务器相关，本地生成
 * @returns {string} 格式为 player_时间戳_随机串
 */
function generatePlayerID() {
    return "player_" + Date.now() + "_" + Math.random().toString(36).substr(2, 9);
}

/**
 * 初始化玩家信息（从 localStorage 读取或创建）
 * 非服务器相关，仅操作本地存储和 DOM
 * 无参数，直接修改全局变量 myPlayerID, myPlayerName，并更新页面上的显示
 * @returns {void}
 */
function initPlayerInfo() {
    myPlayerID = localStorage.getItem("player_id");
    myPlayerName = localStorage.getItem("player_name");

    if (!myPlayerID) {
        myPlayerID = generatePlayerID();
        localStorage.setItem("player_id", myPlayerID);
    }

    if (!myPlayerName) {
        myPlayerName = "游客";
        localStorage.setItem("player_name", myPlayerName);
    }

    $("#player-name-text").text(myPlayerName);
    log(INFO, `玩家初始化完成: ID=${myPlayerID}, 名称=${myPlayerName}`);
}

/**
 * 更新页面上的连接状态显示
 * 非服务器相关，仅 UI 更新
 * @param {boolean} connected - 是否已连接
 * @param {string} reason - 断开原因（可选）
 * @returns {void}
 */
function updateConnectionStatus(connected, reason = "") {
    const $status = $("#connection-status");
    if (!$status.length) return;

    if (connected) {
        $status.html(`<i class="fas fa-circle text-success me-2"></i><span class="text-white-50">已连接</span>`);
    } else {
        $status.html(`<i class="fas fa-circle text-danger me-2"></i><span class="text-white-50">未连接 ${reason ? `(${reason})` : ""}</span>`);
    }
}

// ============================================================
// 类定义
// ============================================================

/**
 * 扑克牌卡片类
 * 非服务器相关，仅前端 UI 与交互
 */
class Card {
    /**
     * 构造函数
     * @param {string} suit - 花色（♥, ♦, ♣, ♠）
     * @param {string} rank - 点数（3,4,...,K,A,2,Joker）
     */
    constructor(suit, rank) {
        this.suit = suit;
        this.rank = rank;
        this.form = `${this.suit}${this.rank}`;
        this.$element = null;
        this.isSelected = false;
        this.isInHand = true;
    }

    /**
     * 渲染卡片到手牌区，并绑定点击事件（仅当在手牌区时）
     * @returns {jQuery} 生成的 DOM 元素
     */
    render() {
        this.$element = $(`
            <div class="playing-card ${this.getColorClass()}" data-suit="${this.suit}" data-rank="${this.rank}">
                <div class="card-corner top-left">${this.rank}<br>${this.suit}</div>
                <div class="card-center">${this.suit}</div>
                <div class="card-corner bottom-right">${this.rank}<br>${this.suit}</div>
            </div>
        `);
        $("#hand-cards").append(this.$element);

        if (this.isInHand) {
            this.$element.on("click", () => this.toggleSelect());
        }
        return this.$element;
    }

    /**
     * 根据花色返回 CSS 类（红色或黑色）
     * @returns {string} "red" 或 ""
     */
    getColorClass() {
        return (this.suit === "♥" || this.suit === "♦") ? "red" : "";
    }

    /**
     * 切换卡片的选中状态（仅在手牌区有效）
     * @returns {void}
     */
    toggleSelect() {
        if (!this.isInHand) return;
        this.isSelected = !this.isSelected;
        this.$element.toggleClass("selected-card", this.isSelected);
        log(PLAYER, `${this.isSelected ? "选中" : "取消选中"} ${this.form}`);
        updateSelectedCards();   // 更新全局选中数组
    }
}

/**
 * 房间类（前端展示用）
 * 非服务器相关，仅用于 UI 渲染
 */
class Room {
    static id_count = 100001;

    /**
     * 构造函数
     * @param {Object} data - 房间数据
     * @param {string} data.roomName - 房间名称
     * @param {string} data.status - 状态 waiting / gaming
     * @param {string} data.owner_id - 房主 ID
     * @param {string} data.owner_name - 房主昵称
     * @param {number} data.currentPlayers - 当前人数
     * @param {number} data.maxPlayers - 最大人数
     */
    constructor(data) {
        this.name = data.roomName;
        this.id = Room.id_count++;
        this.status = data.status;
        this.ownerId = data.owner_id;
        this.ownerName = data.owner_name;
        this.players = data.currentPlayers;
        this.maxPlayers = data.maxPlayers;
        this.$element = null;
    }

    /**
     * 渲染房间到大厅列表
     * @returns {void}
     */
    render() {
        const container = $("#roomListContainer");
        if (!container.length) {
            console.warn("容器 #roomListContainer 不存在");
            return;
        }

        let statusBadge = this.status === "waiting" ? "success" : (this.status === "gaming" ? "danger" : "warning");
        this.$element = $(`
            <div class="room-item d-flex justify-content-between align-items-center flex-wrap">
                <div class="flex-grow-1">
                    <h6 class="mb-1 text-gold"><i class="fas fa-gamepad me-2"></i>${escapeHtml(this.name)}</h6>
                    <div class="small text-white-50">房主: ${escapeHtml(this.ownerName)} | 人数: ${this.players}/${this.maxPlayers}</div>
                    <span class="badge bg-${statusBadge} mt-1">${this.status}</span>
                </div>
                <button class="btn btn-outline-gold btn-sm join-room-btn mt-2 mt-sm-0" 
                        data-roomid="${this.id}" 
                        data-roomname="${this.name}" 
                        data-owner="${this.ownerName}" 
                        ${this.status === "gaming" ? "disabled" : ""}>
                    ${this.status === "gaming" ? "对局中" : "加入房间"} <i class="fas fa-arrow-right ms-1"></i>
                </button>
            </div>
        `);
        container.append(this.$element);
    }
}

// ============================================================
// Socket.IO 连接管理
// ============================================================

/**
 * 初始化 Socket.IO 连接
 * 服务器相关：建立连接，携带玩家信息
 * @param {string|null} serverUrl - 服务器地址，默认 'http://127.0.0.1:5000'
 * @returns {void}
 */
function initSocket(serverUrl = null) {
    if (socket) {
        return
    }

    initPlayerInfo();

    const url = serverUrl || "http://127.0.0.1:5000";
    socket = io(url, {
        query: {
            player_id: myPlayerID,
            player_name: myPlayerName
        }
    });

    handleSocketEvents();
}

/**
 * 绑定所有 Socket 事件处理函数
 * 服务器相关：监听服务器推送的事件，并执行相应操作
 * @returns {void}
 */
function handleSocketEvents() {
    if (!socket) {
        log(ERROR, "socket 对象不存在");
        return;
    }

    // ========== 连接相关事件 ==========
    /**
     * 连接成功事件（服务器推送）
     * 数据格式：无
     */
    socket.on("connect", () => {
        isConnected = true;
        log(INFO, "连接服务器成功！", "connect");
        addSystemMsg("[SYS] 连接服务器成功！");
        addSystemMsg(`你好！ ${myPlayerName}!`);
        updateConnectionStatus(true);

        // 根据当前页面类型请求初始数据
        const pageType = getCurrentPageType();
        if (pageType === "lobby") {
            socket.emit("get_rooms");
        } else if (pageType === "room") {
            const urlParams = new URLSearchParams(window.location.search);
            const roomId = urlParams.get("roomId");
            if (roomId) {
                socket.emit("get_room_info", { room_id: roomId });
            } else {
                log(ERROR, "房间页面缺少 roomId 参数，请从大厅进入");
                addSystemMsg("[ERROR] 房间页面缺少房间 ID，请返回大厅重新加入");
                setTimeout(() => (window.location.href = "lobby.html"), 2000);
            }
        } else if (pageType === "game") {
            // 从 sessionStorage 读取游戏初始数据
            const gameData = sessionStorage.getItem("gameStartData");
            if (gameData) {
                sessionStorage.removeItem("gameStartData");
                const data = JSON.parse(gameData);
                initGamePageWithData(data);
            } else {
                addSystemMsg("[SYS] 未找到游戏数据，请返回大厅重新开始");
                setTimeout(() => (window.location.href = "lobby.html"), 2000);
            }
        }
    });

    /**
     * 连接错误事件（服务器推送）
     * 数据格式：{ message: string }
     */
    socket.on("connect_error", (error) => {
        isConnected = false;
        log(ERROR, `连接错误: ${error.message}`, "connect_error");
        addSystemMsg(`[ERROR] 连接服务器失败: ${error.message}`);
        updateConnectionStatus(false, error.message);
    });

    /**
     * 连接超时事件（服务器推送）
     * 数据格式：无
     */
    socket.on("connect_timeout", () => {
        isConnected = false;
        log(ERROR, "连接超时", "connect_timeout");
        addSystemMsg("[ERROR] 连接服务器超时，请检查网络");
        updateConnectionStatus(false, "连接超时");
    });

    /**
     * 断开连接事件（服务器推送）
     * 数据格式：{ reason: string }
     */
    socket.on("disconnect", (reason) => {
        isConnected = false;
        log(INFO, `断开连接: ${reason}`, "disconnect");
        if (reason === "io server disconnect") {
            addSystemMsg("[SYS] 服务器主动断开连接");
        } else {
            addSystemMsg(`[SYS] 连接断开: ${reason}`);
        }
        updateConnectionStatus(false, reason);
    });

    // ========== 大厅模块事件 ==========
    /**
     * 收到房间列表（服务器推送）
     * 数据格式：{ rooms: [{ room_id, room_name, players, max_players, owner_name }] }
     */
    socket.on("render_rooms", (response) => {
        log(RECEIVE, `收到房间列表数据`, "render_rooms");
        rooms = [];
        if (response.rooms && response.rooms.length) {
            for (let r of response.rooms) {
                const roomData = {
                    roomName: r.room_name,
                    status: "waiting",
                    owner_id: null,
                    owner_name: r.owner_name,
                    currentPlayers: r.players,
                    maxPlayers: r.max_players
                };
                const room = new Room(roomData);
                rooms.push(room);
            }
        }
        renderRooms();
    });

    /**
     * 房间创建成功（服务器推送）
     * 数据格式：{ success: bool, room_id, room_name, max_players, owner_id, owner_name, message? }
     */
    socket.on("room_created", (response) => {
        log(RECEIVE, `房间创建成功: ${JSON.stringify(response)}`, "room_created");
        if (response.success) {
            addSystemMsg(`房间 "${response.room_name}" 创建成功！`);
            window.location.href = `room.html?roomId=${response.room_id}&roomName=${encodeURIComponent(response.room_name)}&maxPlayers=${response.max_players}`;
        } else {
            addSystemMsg(`[ERROR] 创建房间失败: ${response.message}`);
        }
    });

    // ========== 房间模块事件 ==========
    /**
     * 加入房间成功（服务器推送）
     * 数据格式：{ success: bool, room_id, room_name, max_players, owner_id, owner_name, players, message? }
     */
    socket.on("room_joined", (response) => {
        log(RECEIVE, `加入房间成功: ${JSON.stringify(response)}`, "room_joined");
        if (response.success) {
            addSystemMsg(`成功加入房间 ${response.room_name}！`);
            window.location.href = `room.html?roomId=${response.room_id}&roomName=${encodeURIComponent(response.room_name)}&maxPlayers=${response.max_players}`;
        } else {
            addSystemMsg(`[ERROR] 加入房间失败: ${response.message}`);
        }
    });

    /**
     * 房间信息更新（服务器推送，广播）
     * 数据格式：{ room_id, room_name, max_players, owner_id, owner_name, players, status }
     */
    socket.on("room_update", (data) => {
        log(RECEIVE, `房间信息更新`, "room_update");
        updateRoomUI(data);
    });

    /**
     * 获取房间详细信息的结果（服务器推送）
     * 数据格式：{ success: bool, room_id, room_name, max_players, owner_id, owner_name, players, status, message? }
     */
    socket.on("room_info", (response) => {
        log(RECEIVE, `收到房间详细信息`, "room_info");
        if (response.success) {
            updateRoomUI(response);
        } else {
            addSystemMsg(`[ERROR] 获取房间信息失败: ${response.message}`);
        }
    });

    /**
     * 聊天消息广播（服务器推送）
     * 数据格式：{ sender_name: string, message: string, timestamp: int }
     */
    socket.on("chat_message", (data) => {
        log(RECEIVE, `收到聊天消息: ${data.sender_name}: ${data.message}`, "chat_message");
        addChatMessage(data.sender_name, data.message);
    });

    /**
     * 离开房间成功（服务器推送）
     * 数据格式：{ room_id }
     */
    socket.on("leave_room_success", (data) => {
        log(RECEIVE, `离开房间成功`, "leave_room_success");
        window.location.href = "lobby.html";
    });

    // ========== 游戏模块事件 ==========
    /**
     * 游戏开始（服务器推送，广播）
     * 数据格式：{ hand: [{suit, rank}], first_player: {id, name}, room: {...} }
     */
    socket.on("game_start", (data) => {
        log(RECEIVE, `游戏开始`, "game_start");
        // 存储游戏初始数据到 sessionStorage，然后跳转到游戏页面
        const gameData = {
            hand: data.hand,
            first_player: data.first_player,
            room: data.room
        };
        sessionStorage.setItem("gameStartData", JSON.stringify(gameData));
        window.location.href = "card.html";
    });

    /**
     * 出牌结果（服务器推送）
     * 数据格式：{ success: bool, message?: string, cards?: [{suit, rank}] }
     */
    socket.on("play_cards_result", (response) => {
        if (response.success) {
            log(SUCCESS, `出牌成功`, "play_cards_result");
            playSelectedCards();
        } else {
            log(ERROR, `${response.message}`, "play_cards_result");
            addSystemMsg(`[ERROR] ${response.message}`);
            clearSelectedCards();
        }
    });

    /**
     * 对手出牌通知（服务器推送，广播给其他玩家）
     * 数据格式：{ player_name: string, cards: [{suit, rank}] }
     */
    socket.on("opponent_played", (data) => {
        log(RECEIVE, `对手出牌: ${data.player_name} 打出 ${data.cards.map(c => `${c.suit}${c.rank}`).join(", ")}`, "opponent_played");
        addSystemMsg(`[GAME] ${data.player_name} 打出: ${data.cards.map(c => `${c.suit}${c.rank}`).join(", ")}`);
        displayOpponentCards(data.cards);
    });

    /**
     * 回合变更（服务器推送，广播）
     * 数据格式：{ next_player: {id, name} }
     */
    socket.on("turn_changed", (data) => {
        log(RECEIVE, `回合变更: 下一个玩家 ${data.next_player.name}`, "turn_changed");
        addSystemMsg(`[GAME] 轮到 ${data.next_player.name} 出牌`);
        updateTurnIndicator(data.next_player.id);
        if (data.next_player.id === myPlayerID) {
            togglePlayButton(false);
            togglePassButton(false);
        } else {
            togglePlayButton(true);
            togglePassButton(true);
        }
    });

    /**
     * 玩家过牌通知（服务器推送，广播）
     * 数据格式：{ player_name: string }
     */
    socket.on("player_passed", (data) => {
        log(RECEIVE, `玩家过牌: ${data.player_name}`, "player_passed");
        addSystemMsg(`[GAME] ${data.player_name} 选择了过牌`);
    });

    /**
     * 小轮结束（服务器推送，广播）
     * 数据格式：{ winner: string, loot: int, round_cards: [string] }
     */
    socket.on("round_end", (data) => {
        log(RECEIVE, `小轮结束，胜者 ${data.winner}，获得 ${data.loot} 张战利品`, "round_end");
        addSystemMsg(`[GAME] 本轮结束，${data.winner} 获得 ${data.loot} 张战利品`);
        $("#play-cards-area").empty();
    });

    /**
     * 新的一轮开始（服务器推送，广播）
     * 数据格式：{ first_player: string }
     */
    socket.on("new_round", (data) => {
        log(RECEIVE, `新的一轮开始，先手玩家 ${data.first_player}`, "new_round");
        addSystemMsg(`[GAME] 新的一轮开始，先手玩家已确定`);
        $("#play-cards-area").empty();
    });

    /**
     * 补牌通知（服务器推送，单独发给玩家）
     * 数据格式：{ cards: [{suit, rank}] }
     */
    socket.on("draw_cards", (data) => {
        log(RECEIVE, `补牌`, "draw_cards");
        const newCards = data.cards.map(cardData => new Card(cardData.suit, cardData.rank));
        newCards.forEach(card => {
            card.render();
            hands.push(card);
        });
        updateHandCount();
        addSystemMsg(`[GAME] 补发 ${newCards.length} 张牌`);
    });

    /**
     * 游戏结束（服务器推送，广播）
     * 数据格式：{ winner: {id, name, ...} }
     */
    socket.on("game_over", (data) => {
        log(RECEIVE, `游戏结束，胜利者 ${data.winner.name}`, "game_over");
        addSystemMsg(`[GAME] 游戏结束！胜利者是 ${data.winner.name}`);
        setTimeout(() => {
            window.location.href = "lobby.html";
        }, 3000);
    });

    /**
     * 通用错误事件（服务器推送）
     * 数据格式：{ message: string }
     */
    socket.on("error", (data) => {
        log(ERROR, data.message, "error");
        addSystemMsg(`[ERROR] ${data.message}`);
    });
}

// ============================================================
// 页面通用初始化
// ============================================================

/**
 * 获取当前页面类型（lobby / room / game）
 * 非服务器相关，仅根据 URL 路径判断
 * @returns {string} 'lobby' | 'room' | 'game'
 */
function getCurrentPageType() {
    const path = window.location.pathname;
    const fileName = path.split("/").pop();
    // 根路径或 lobby.html 都是大厅
    if (fileName === "" || fileName === "lobby.html") {
        return "lobby";
    }
    if (fileName === "room.html") {
        return "room";
    }
    if (fileName === "card.html") {
        return "game";
    }
    // 默认按大厅处理
    return "lobby";
}

/**
 * 页面 DOM 加载完成后的初始化入口
 * @returns {void}
 */
$(document).ready(function() {
    log(INFO, "DOM 已就绪");
    if(!socket){initSocket();}
    else {log(INFO, '连接已存在！')}


    const pageType = getCurrentPageType();
    if (pageType === "lobby") {
        initLobbyPage();
    } else if (pageType === "room") {
        initRoomPage();
    } else if (pageType === "game") {
        // 游戏页面初始化在 connect 事件中完成，但需要绑定按钮事件
        initGamePage();
    }
});

// ============================================================
// 大厅模块函数
// ============================================================

/**
 * 大厅页面初始化（绑定事件、初始数据请求）
 * 非服务器相关，仅绑定 UI 事件
 * @returns {void}
 */
function initLobbyPage() {
    // 绑定创建房间按钮
    $("#confirmCreateRoomBtn").on("click", handleCreateRoom);
    $("#refreshRoomsBtn").on("click", refreshRoomList);
    // 个人信息显示
    $("#playerUid").text(myPlayerID);
    $("#profileNickname").text(myPlayerName);
    // 金币余额（模拟，可后续对接）
    $("#playerCoins").text("8888");
    $("#refreshCoinsBtn").on("click", () => {
        addSystemMsg("[SYS] 金币余额刷新功能暂未开放");
    });
    // 复制 UID
    $(".copy-uid-btn").on("click", () => {
        navigator.clipboard.writeText(myPlayerID);
        addSystemMsg("[SYS] UID 已复制到剪贴板");
    });
}

/**
 * 渲染房间列表（从 rooms 数组生成）
 * 非服务器相关，仅 UI 渲染
 * @returns {void}
 */
function renderRooms() {
    const container = $("#roomListContainer");
    if (!container.length) return;
    container.empty();
    rooms.forEach(room => room.render());
    // 绑定加入按钮事件
    $(".join-room-btn").off("click").on("click", function() {
        const roomId = $(this).data("roomid");
        const roomName = $(this).data("roomname");
        joinRoom(roomId, roomName);
    });
}

/**
 * 请求刷新房间列表
 * 服务器相关：发送端，不携带数据，发送 get_rooms 事件
 * @returns {void}
 */
function refreshRoomList() {
    log(PLAYER, "点击刷新房间列表");
    socket.emit("get_rooms");
}

/**
 * 创建房间（发送创建请求）
 * 服务器相关：发送端，携带数据 { name, max_players }
 * 前端发送数据格式：{ name: string, max_players: number }
 * @returns {void}
 */
function handleCreateRoom() {
    const roomName = $("#roomNameInput").val();
    const maxPlayers = $("#maxPlayersSelect").val();
    if (!roomName.trim()) {
        addSystemMsg("[ERROR] 房间名称不能为空");
        return;
    }
    const data = {
        name: roomName,
        max_players: parseInt(maxPlayers, 10)
    };
    log(SEND, `创建房间: ${JSON.stringify(data)}`, "create_room");
    socket.emit("create_room", data);
    $("#createRoomModal").modal("hide");
}

/**
 * 加入房间
 * 服务器相关：发送端，携带数据 { room_id }
 * @param {number|string} roomId - 房间 ID
 * @param {string} roomName - 房间名称（仅用于日志）
 * @returns {void}
 */
function joinRoom(roomId, roomName) {
    log(PLAYER, `尝试加入房间 ${roomName} (${roomId})`);
    socket.emit("join_room", { room_id: roomId });
}

// ============================================================
// 房间模块函数
// ============================================================

/**
 * 房间页面初始化
 * 非服务器相关，绑定 UI 事件，并请求房间信息
 * @returns {void}
 */
function initRoomPage() {
    // 从 URL 获取房间参数（用于显示，实际数据由后端返回）
    const urlParams = new URLSearchParams(window.location.search);
    const roomId = urlParams.get("roomId");
    const roomName = decodeURIComponent(urlParams.get("roomName") || "");
    const maxPlayers = parseInt(urlParams.get("maxPlayers") || "4");

    $("#roomIdDisplay").text(roomId);
    $("#roomNameDisplay").text(roomName);
    $("#playerCountDisplay").text(`0/${maxPlayers}`);

    // 绑定按钮事件
    $("#readyButton").on("click", () => socket.emit("toggle_ready"));
    $("#startGameButton").on("click", () => socket.emit("start_game"));
    $("#leaveRoomButton").on("click", leaveRoom);
    $("#sendChatBtn").on("click", sendChatMessage);
    $("#clearChatBtn").on("click", clearChat);
    $("#chatInput").on("keypress", function(e) {
        if (e.which === 13) sendChatMessage();
    });

    // 发送请求获取房间信息（已在 connect 中发送，但这里再次确保）
    socket.emit("get_room_info", { room_id: roomId });
}

/**
 * 更新房间 UI（玩家列表、状态等）
 * 非服务器相关，根据后端数据刷新界面
 * @param {Object} data - 房间数据
 * @param {string} data.room_id
 * @param {string} data.room_name
 * @param {number} data.max_players
 * @param {string} data.owner_id
 * @param {string} data.owner_name
 * @param {Array} data.players - [{ id, name, ready, isOwner }]
 * @param {string} data.status - waiting / playing
 * @returns {void}
 */
function updateRoomUI(data) {
    $("#roomNameDisplay").text(data.room_name);
    $("#roomIdDisplay").text(data.room_id);
    $("#roomOwnerDisplay").text(data.owner_name);
    $("#playerCountDisplay").text(`${data.players.length}/${data.max_players}`);
    $("#roomStatusBadge").text(data.status === "waiting" ? "等待中" : "对局中");
    updatePlayersList(data.players, data.owner_id);
    updateStartButtonState(data);
}

/**
 * 更新玩家列表显示
 * 非服务器相关，仅 UI 渲染
 * @param {Array} players - [{ id, name, ready, isOwner }]
 * @param {string} ownerId - 房主 ID
 * @returns {void}
 */
function updatePlayersList(players, ownerId) {
    const container = $("#playersListContainer");
    if (!players.length) {
        container.html('<div class="col-12 text-center text-white-50">暂无玩家，等待加入...</div>');
        return;
    }
    let html = "";
    players.forEach(player => {
        const isCurrent = (player.id === myPlayerID);
        const readyClass = player.ready ? "ready" : "not-ready";
        const readyText = player.ready ? "已准备" : "未准备";
        const readyBadgeClass = player.ready ? "bg-success" : "bg-secondary";
        const ownerIcon = (player.id === ownerId) ? '<i class="fas fa-crown text-warning ms-1"></i>' : "";
        html += `
            <div class="col-md-6">
                <div class="player-card ${readyClass}">
                    <div class="d-flex justify-content-between align-items-center">
                        <div>
                            <i class="fas fa-user-circle fa-2x text-gold me-2"></i>
                            <strong class="text-white">${escapeHtml(player.name)}</strong> ${ownerIcon}
                            ${isCurrent ? '<span class="badge bg-info ms-1">你</span>' : ""}
                        </div>
                        <span class="ready-badge ${readyBadgeClass}">${readyText}</span>
                    </div>
                </div>
            </div>
        `;
    });
    const maxPlayers = parseInt($("#playerCountDisplay").text().split("/")[1]);
    const emptySlots = maxPlayers - players.length;
    for (let i = 0; i < emptySlots; i++) {
        html += `
            <div class="col-md-6">
                <div class="player-card" style="opacity:0.6; border-left-color:#6c757d;">
                    <div class="d-flex justify-content-between">
                        <div><i class="fas fa-user-slash me-2"></i> 等待加入...</div>
                    </div>
                </div>
            </div>
        `;
    }
    container.html(html);
}

/**
 * 更新开始按钮状态（根据房主身份和全准备）
 * 非服务器相关，仅 UI 控制
 * @param {Object} data - 房间数据（同 updateRoomUI）
 * @returns {void}
 */
function updateStartButtonState(data) {
    const currentPlayer = data.players.find(p => p.id === myPlayerID);
    const isOwner = (currentPlayer && currentPlayer.id === data.owner_id);
    const allReady = data.players.length >= 2 && data.players.every(p => p.ready === true);
    const canStart = isOwner && allReady && data.status === "waiting";
    $("#startGameButton").prop("disabled", !canStart);
    if (!isOwner && data.status === "waiting") {
        $("#startGameButton").prop("title", "只有房主可以开始游戏");
    } else if (!allReady && isOwner && data.status === "waiting") {
        $("#startGameButton").prop("title", "需要所有玩家准备");
    } else {
        $("#startGameButton").prop("title", "");
    }
    // 准备按钮文字切换
    if (currentPlayer) {
        const isReady = currentPlayer.ready;
        $("#readyButton").html(isReady ? '<i class="fas fa-times-circle me-2"></i>取消准备' : '<i class="fas fa-check-circle me-2"></i>准备');
        $("#readyButton").removeClass("btn-ready btn-secondary").addClass(isReady ? "btn-secondary" : "btn-ready");
    }
}

/**
 * 离开房间（主动触发）
 * 服务器相关：发送端，不携带数据，发送 leave_room 事件
 * @returns {void}
 */
function leaveRoom() {
    if (confirm("确定要离开房间吗？")) {
        socket.emit("leave_room");
    }
}

/**
 * 发送聊天消息
 * 服务器相关：发送端，携带数据 { message }
 * @returns {void}
 */
function sendChatMessage() {
    const msg = $("#chatInput").val().trim();
    if (!msg) return;
    socket.emit("send_chat", { message: msg });
    $("#chatInput").val("");
}

/**
 * 清空聊天记录（仅本地）
 * 非服务器相关，仅清空聊天区域
 * @returns {void}
 */
function clearChat() {
    $("#chatMessages").html('<div class="chat-message system-msg"><i class="far fa-clock"></i> 聊天记录已清空</div>');
}

/**
 * 添加聊天消息到聊天区域
 * 非服务器相关，仅 UI 操作
 * @param {string} sender - 发送者名称
 * @param {string} message - 消息内容
 * @param {boolean} isSystem - 是否为系统消息
 * @returns {void}
 */
function addChatMessage(sender, message, isSystem = false) {
    const $container = $("#chatMessages");
    const time = new Date().toLocaleTimeString();
    let $msgDiv = $('<div class="chat-message"></div>');
    if (isSystem) {
        $msgDiv.html(`<i class="far fa-clock text-gold me-1"></i> <span class="system-msg">[${time}] ${escapeHtml(message)}</span>`);
    } else {
        $msgDiv.html(`<strong class="text-gold">${escapeHtml(sender)}</strong> <span class="text-white-50">${time}</span><br>${escapeHtml(message)}`);
    }
    $container.append($msgDiv);
    $container.scrollTop($container[0].scrollHeight);
    while ($container.children().length > 100) {
        $container.children().first().remove();
    }
}

// ============================================================
// 游戏模块函数
// ============================================================

/**
 * 游戏页面初始化（绑定按钮事件）
 * 非服务器相关，仅绑定 UI 事件
 * @returns {void}
 */
function initGamePage() {
    $("#play-button").on("click", function() {
        log(PLAYER, "玩家点击了“出牌”按钮");
        const result = handlePlayButtonClick();
        if (!result.success) {
            addSystemMsg(`[ERROR] ${result.msg}`);
        }
        log(result.success ? SUCCESS : ERROR, result.msg);
    });

    $("#pass-button").on("click", function() {
        log(PLAYER, "玩家点击了“过牌”按钮");
        addSystemMsg("[SYS] 玩家选择过牌");
        clearSelectedCards();
        socket.emit("pass_turn");
    });
}

/**
 * 使用从 sessionStorage 读取的数据初始化游戏页面
 * 非服务器相关，仅渲染手牌和界面状态
 * @param {Object} data - 游戏初始数据
 * @param {Array} data.hand - [{suit, rank}]
 * @param {Object} data.first_player - {id, name}
 * @param {Object} data.room - 房间信息
 * @returns {void}
 */
function initGamePageWithData(data) {
    gameFirstPlayer = data.first_player;
    gameRoomInfo = data.room;

    $("#hand-cards").empty();
    $("#play-cards-area").empty();

    hands = data.hand.map(cardData => new Card(cardData.suit, cardData.rank));
    hands.forEach(card => card.render());
    updateHandCount();

    updateGameInfo();

    if (gameFirstPlayer.id === myPlayerID) {
        togglePlayButton(false);
        togglePassButton(false);
        addSystemMsg("[GAME] 轮到您出牌！");
    } else {
        togglePlayButton(true);
        togglePassButton(true);
        addSystemMsg(`[GAME] 先手玩家是 ${gameFirstPlayer.name}，请等待对方出牌`);
    }
}

/**
 * 更新游戏信息区（战利品、分数等，暂未实现）
 * 非服务器相关，预留接口
 * @returns {void}
 */
function updateGameInfo() {
    // 预留，可根据后端推送的数据更新
}

/**
 * 切换出牌按钮禁用状态
 * 非服务器相关，仅 UI 控制
 * @param {boolean} disabled - 是否禁用
 * @returns {void}
 */
function togglePlayButton(disabled) {
    $("#play-button").prop("disabled", disabled);
}

/**
 * 切换过牌按钮禁用状态
 * 非服务器相关，仅 UI 控制
 * @param {boolean} disabled - 是否禁用
 * @returns {void}
 */
function togglePassButton(disabled) {
    $("#pass-button").prop("disabled", disabled);
}

/**
 * 处理出牌按钮点击，收集选中的卡牌并发送到服务器
 * 服务器相关：发送端，携带数据 [{ index, form }]
 * @returns {Object} { success: boolean, msg: string, data?: array }
 */
function handlePlayButtonClick() {
    if (selectedCards.length === 0) {
        return { success: false, msg: "没有选中卡牌" };
    }

    const cardsToPlay = selectedCards.map(card => ({
        index: hands.indexOf(card),
        form: card.form
    }));

    socket.emit("play_cards", cardsToPlay);
    return {
        success: true,
        msg: `尝试出牌: ${cardsToPlay.map(c => c.form).join(", ")}`,
        data: cardsToPlay
    };
}

/**
 * 执行出牌（服务器确认后调用）
 * 非服务器相关，将选中的卡片移动到出牌区，并从手牌数组中移除
 * @returns {void}
 */
function playSelectedCards() {
    const cardsToPlay = [...selectedCards];
    const cardForms = cardsToPlay.map(c => c.form);

    $("#play-cards-area").empty();

    cardsToPlay.forEach(card => {
        card.$element.detach();
        $("#play-cards-area").append(card.$element);
        card.$element.removeClass("selected-card").addClass("played-card");
        card.isSelected = false;
        card.isInHand = false;
    });

    hands = hands.filter(card => !cardsToPlay.includes(card));
    log(SUCCESS, `出牌: ${cardForms.join(", ")}`);
    addSystemMsg(`[SYS] 玩家【我】出牌: ${cardForms.join(", ")}`);

    selectedCards = [];
    selectedCardsInfo = [];
    updateHandCount();
}

/**
 * 更新选中的卡片数组（由 Card.toggleSelect 调用）
 * 非服务器相关，同步 UI 和内部状态
 * @returns {void}
 */
function updateSelectedCards() {
    selectedCards = hands.filter(card => card.isSelected);
    selectedCardsInfo = selectedCards.map(card => card.form);
    if (selectedCardsInfo.length) {
        log(INFO, `状态变更：已选中卡牌为 ${selectedCardsInfo.join(", ")}`);
        addSystemMsg(`[SYS] 已选中卡牌 ${selectedCardsInfo.join(", ")}`);
    }
}

/**
 * 清空所有选中的卡片
 * 非服务器相关，仅清除选中状态
 * @returns {void}
 */
function clearSelectedCards() {
    log(INFO, `清空手牌选择, 当前选中: ${selectedCardsInfo.join(", ")}`);
    hands.forEach(card => {
        card.isSelected = false;
        if (card.$element) card.$element.removeClass("selected-card");
    });
    selectedCards = [];
    selectedCardsInfo = [];
    addSystemMsg("[SYS] 已清空选中卡牌");
}

/**
 * 更新手牌数量显示
 * 非服务器相关，仅更新 DOM
 * @returns {void}
 */
function updateHandCount() {
    const handCount = hands.length;
    $(".hand-area h5").text(`你的手牌 (${handCount}张)`);
}

/**
 * 更新回合指示器（根据当前玩家 ID 高亮头像）
 * 非服务器相关，预留接口
 * @param {string} nextPlayerId - 下一个玩家的 ID
 * @returns {void}
 */
function updateTurnIndicator(nextPlayerId) {
    // 可后续实现根据玩家 ID 更新界面
}

/**
 * 在出牌区显示对手出的牌
 * 非服务器相关，仅 UI 展示
 * @param {Array} cards - [{suit, rank}]
 * @returns {void}
 */
function displayOpponentCards(cards) {
    const $area = $("#play-cards-area");
    $area.empty();
    cards.forEach(cardData => {
        const $card = $(`
            <div class="playing-card ${cardData.suit === "♥" || cardData.suit === "♦" ? "red" : ""} played-card">
                <div class="card-corner top-left">${cardData.rank}<br>${cardData.suit}</div>
                <div class="card-center">${cardData.suit}</div>
                <div class="card-corner bottom-right">${cardData.rank}<br>${cardData.suit}</div>
            </div>
        `);
        $area.append($card);
    });
}

// ============================================================
// 导航栏相关函数（编辑昵称等）
// ============================================================

/**
 * 显示修改昵称模态框
 * 非服务器相关，仅弹出模态框
 * @returns {void}
 */
function showEditNameModal() {
    const modal = new bootstrap.Modal(document.getElementById("editNameModal"));
    $("#newNameInput").val(myPlayerName);
    modal.show();
}

/**
 * 保存昵称（通用版本，供大厅/房间/游戏页面调用）
 * 服务器相关：发送端，携带数据 name (string)，发送 change_player_name 事件
 * 前端发送数据格式：string
 * @returns {void}
 */
function saveName() {
    const newName = $("#newNameInput").val().trim();
    if (!newName || newName === myPlayerName) {
        $("#editNameModal").modal("hide");
        return;
    }
    const oldName = myPlayerName;
    myPlayerName = newName;
    localStorage.setItem("player_name", myPlayerName);
    $("#player-name-text").text(myPlayerName);

    socket.emit("change_player_name", newName);

    log(PLAYER, `昵称已从 "${oldName}" 改为 "${myPlayerName}"`);
    addSystemMsg(`[SYS] 成功更名为 "${myPlayerName}"`);
    $("#editNameModal").modal("hide");
}

// 为了兼容 HTML 中可能存在的 onclick 调用，暴露全局函数
window.showEditNameModal = showEditNameModal;
window.saveName = saveName;