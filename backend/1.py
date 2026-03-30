from flask import Flask, request, send_from_directory
from flask_socketio import SocketIO, emit, join_room, leave_room
import io
import os
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from room_manager import rooms, Room
from player import Player
from game_manager import Game
from log import Log
from database import Database


base_dir = os.path.dirname(os.path.abspath(__file__))
frontend_dir = os.path.join(os.path.dirname(base_dir), 'frontend')

app = Flask(__name__, static_folder=frontend_dir, static_url_path='', template_folder=frontend_dir)
app.config['SECRET_KEY'] = 'you-will-never-guess'

socketio = SocketIO(app, cors_allowed_origins='*')


@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'test.html')


project_root = os.path.dirname(base_dir)
db_name = os.path.join(project_root, 'players.db')

HEARTBEAT_TIMEOUT_SECONDS = 5
OFFLINE_GRACE_SECONDS = 15
PRESENCE_SWEEP_INTERVAL_SECONDS = 1

online_players = {}  # key=sid, value=Player
players_by_id = {}  # key=player_id, value=Player
presence_monitor_started = False


def get_player_record(player_id):
    with Database(db_name) as db:
        player_info = db.fetch_one('SELECT * FROM players WHERE id = ?', (player_id,))
        Log.log(Log.INFO, f'从数据库中获取的数据为: {player_info}')
    return player_info


def ensure_database_ready():
    with Database(db_name) as db:
        db.create_table(
            'players',
            'id TEXT PRIMARY KEY, name TEXT NOT NULL, score INTEGER NOT NULL DEFAULT 0',
        )


def add_player_to_db(player):
    player_info = get_player_record(player.id)
    if player_info:
        Log.log(Log.INFO, f'玩家{player.name}验证通过！')
        return

    with Database(db_name) as db:
        db.insert('players', {'id': player.id, 'name': player.name})
        Log.log(Log.SUCCESS, '新玩家已存入数据库。')


def update_player_to_db(player):
    data = {'name': player.name, 'score': player.score}
    with Database(db_name) as db:
        db.update('players', data, 'id = ?', (player.id,))
        Log.log(Log.SUCCESS, f'玩家{player.name}数据库状态已更新。')


def ensure_presence_monitor_started():
    global presence_monitor_started
    if presence_monitor_started:
        return
    socketio.start_background_task(presence_monitor_loop)
    presence_monitor_started = True


def get_room_by_player(player):
    if not player:
        Log.log(Log.ERROR, '玩家实例不存在')
        return None
    if not isinstance(rooms, list):
        Log.log(Log.ERROR, 'rooms 变量不是列表，可能被意外修改')
        return None
    return next((room for room in rooms if player in room.players), None)


def get_grace_remaining_seconds(player, now=None):
    if not player or not player.disconnect_deadline_at:
        return 0
    now = now or time.time()
    remaining = player.disconnect_deadline_at - now
    if remaining <= 0:
        return 0
    return int(remaining + 0.999)


def get_room_offline_players(room, now=None):
    now = now or time.time()
    offline_players = []
    for player in room.players:
        if not player.is_online:
            offline_players.append({
                'id': player.id,
                'name': player.name,
                'grace_remaining_seconds': get_grace_remaining_seconds(player, now),
            })
    return offline_players


def count_online_players(room):
    return sum(1 for player in room.players if player.is_online)


def remove_sid_from_room(room_id, sid):
    if not room_id or not sid:
        return
    socketio.server.leave_room(sid, room_id, namespace='/')


def player_join_room(player, room):
    if not player or not room:
        Log.log(Log.ERROR, '玩家或房间实例不存在')
        return
    if player in room.players:
        Log.log(Log.ERROR, f'玩家 {player.name} 已存在于房间 {room.id} 中')
        return
    room.players.append(player)
    Log.log(Log.BROADCAST, f'玩家 {player.name} 加入房间 {room.id}')


def room_to_dict(room, now=None):
    now = now or time.time()
    players = []
    for player in room.players:
        players.append({
            'id': player.id,
            'name': player.name,
            'ready': player.ready,
            'isOwner': player == room.owner,
            'is_online': player.is_online,
        })

    offline_players = get_room_offline_players(room, now)
    max_grace = max((item['grace_remaining_seconds'] for item in offline_players), default=0)
    paused = bool(room.game and room.game.paused)
    pause_reason = room.game.pause_reason if room.game and room.game.pause_reason else None

    return {
        'room_id': room.id,
        'room_name': room.name,
        'max_players': room.max_players,
        'owner_id': room.owner.id if room.owner else None,
        'owner_name': room.owner.name if room.owner else None,
        'players': players,
        'status': room.game_state,
        'paused': paused,
        'pause_reason': pause_reason,
        'offline_players': offline_players,
        'grace_remaining_seconds': max_grace,
        'online_count': count_online_players(room),
    }


def serialize_cards(cards):
    return [card.to_dict() for card in cards]


def build_game_restore_payload(room, player):
    game = room.game
    current_player = game.current_player.to_dict() if game and game.current_player else None
    table_cards = []
    if game and game.last_play:
        table_cards = serialize_cards(game.last_play.get('cards', []))

    can_pass = False
    if game and current_player and current_player['id'] == player.id and game.last_play:
        can_pass = True

    snapshot = room_to_dict(room)
    return {
        'room': snapshot,
        'hand': serialize_cards(player.hand),
        'current_player': current_player,
        'table_cards': table_cards,
        'can_pass': can_pass,
        'offline_players': snapshot['offline_players'],
        'grace_remaining_seconds': snapshot['grace_remaining_seconds'],
        'pause_reason': snapshot['pause_reason'],
        'paused': snapshot['paused'],
    }


def broadcast_rooms_list():
    waiting_rooms = []
    for room in rooms:
        if room.game_state != 'waiting':
            continue
        if len(room.players) >= room.max_players:
            continue
        if any(not player.is_online for player in room.players):
            continue
        waiting_rooms.append({
            'room_id': room.id,
            'room_name': room.name,
            'players': len(room.players),
            'max_players': room.max_players,
            'owner_name': room.owner.name if room.owner else '无',
        })
    Log.log(Log.BROADCAST, f'房间列表广播: {waiting_rooms}')
    socketio.emit('render_rooms', {'rooms': waiting_rooms})


def emit_room_presence(room, now=None):
    snapshot = room_to_dict(room, now)
    socketio.emit('room_update', snapshot, room=room.id)
    socketio.emit(
        'player_presence_changed',
        {
            'room': snapshot,
            'online_count': snapshot['online_count'],
            'offline_players': snapshot['offline_players'],
            'grace_remaining_seconds': snapshot['grace_remaining_seconds'],
        },
        room=room.id,
    )
    return snapshot


def emit_game_suspended(room, reason=None, now=None):
    if not room.game or room.game_state != 'playing':
        return
    snapshot = room_to_dict(room, now)
    socketio.emit(
        'game_suspended',
        {
            'room': snapshot,
            'reason': reason or snapshot['pause_reason'] or 'player_offline',
            'offline_players': snapshot['offline_players'],
            'grace_remaining_seconds': snapshot['grace_remaining_seconds'],
            'online_count': snapshot['online_count'],
        },
        room=room.id,
    )


def emit_game_resumed(room):
    if not room.game or room.game_state != 'playing':
        return
    snapshot = room_to_dict(room)
    socketio.emit('room_update', snapshot, room=room.id)
    socketio.emit(
        'game_resumed',
        {
            'room': snapshot,
            'online_count': snapshot['online_count'],
        },
        room=room.id,
    )


def mark_player_offline(player, reason='disconnect', clear_sid=True):
    room = get_room_by_player(player)

    if clear_sid and player.sid:
        old_sid = player.sid
        online_players.pop(old_sid, None)
        if room:
            remove_sid_from_room(room.id, old_sid)
        player.sid = None

    player.is_online = False
    player.last_heartbeat_at = None

    if room:
        player.disconnect_deadline_at = time.time() + OFFLINE_GRACE_SECONDS
        if room.game_state == 'playing' and room.game:
            room.game.paused = True
            room.game.pause_reason = 'player_offline'
        emit_room_presence(room)
        if room.game_state == 'playing' and room.game:
            emit_game_suspended(room, reason=reason)
        broadcast_rooms_list()
    else:
        player.disconnect_deadline_at = None


def refresh_player_online_state(player):
    player.is_online = True
    player.last_heartbeat_at = time.time()
    player.disconnect_deadline_at = None


def finish_game(room, winner, reason='normal', exclude_sid=None):
    if not room.game:
        return None

    result = room.game.end_game(winner, reason=reason)
    for current_player in room.players:
        update_player_to_db(current_player)

    socketio.emit(
        'game_over',
        {
            'winner': result['winner'].to_dict() if result['winner'] else None,
            'reason': result['reason'],
            'room': room_to_dict(room),
        },
        room=room.id,
        skip_sid=exclude_sid,
    )
    broadcast_rooms_list()
    return result


def finalize_player_departure(player, room, reason='leave_room', keep_connection=False, exclude_sid=None):
    if player not in room.players:
        return

    was_playing = bool(room.game and not room.game.game_over and room.game_state == 'playing')
    if was_playing:
        finish_game(room, None, reason=reason, exclude_sid=exclude_sid)

    if player in room.players:
        room.players.remove(player)

    active_sid = player.sid if keep_connection else None
    if player.sid:
        remove_sid_from_room(room.id, player.sid)

    player.ready = False
    player.clear_hand()
    player.loot = 0
    player.score = 0
    player.disconnect_deadline_at = None

    if keep_connection:
        player.is_online = True
        player.last_heartbeat_at = time.time()
        player.sid = active_sid
    else:
        player.is_online = False
        player.last_heartbeat_at = None
        player.sid = None

    if room.owner == player:
        room.owner = room.players[0] if room.players else None
        if room.owner:
            Log.log(Log.INFO, f'房主转移：{room.owner.name} 成为新房主')

    if not room.players:
        if room in rooms:
            rooms.remove(room)
        Log.log(Log.INFO, f'房间 {room.id} 已空，已销毁')
        broadcast_rooms_list()
        return

    emit_room_presence(room)
    broadcast_rooms_list()


def maybe_resume_game(room):
    if not room.game or room.game_state != 'playing':
        return
    if any(not player.is_online for player in room.players):
        return
    if room.game.paused:
        room.game.paused = False
        room.game.pause_reason = None
        emit_game_resumed(room)


def finalize_offline_timeout(player):
    room = get_room_by_player(player)
    if not room:
        player.disconnect_deadline_at = None
        return

    current_sid = player.sid
    if current_sid:
        socketio.emit(
            'session_invalidated',
            {
                'reason': 'offline_grace_expired',
                'clear_context': True,
                'message': '重连等待时间已过，原房间或牌局资格已失效。',
            },
            room=current_sid,
        )

    finalize_player_departure(
        player,
        room,
        reason='offline_timeout',
        keep_connection=bool(current_sid),
        exclude_sid=current_sid,
    )


def presence_monitor_loop():
    while True:
        now = time.time()

        for player in list(players_by_id.values()):
            room = get_room_by_player(player)
            if not room:
                continue

            if player.is_online and player.last_heartbeat_at:
                if now - player.last_heartbeat_at > HEARTBEAT_TIMEOUT_SECONDS:
                    if player.sid:
                        old_sid = player.sid
                        online_players.pop(old_sid, None)
                        socketio.server.leave_room(old_sid, room.id, namespace='/')
                        player.sid = None
                    mark_player_offline(player, reason='heartbeat_timeout', clear_sid=False)

            if (not player.is_online and player.disconnect_deadline_at and
                    now >= player.disconnect_deadline_at):
                finalize_offline_timeout(player)

        for room in list(rooms):
            offline_players = get_room_offline_players(room, now)
            if not offline_players:
                continue
            emit_room_presence(room, now)

        socketio.sleep(PRESENCE_SWEEP_INTERVAL_SECONDS)


ensure_database_ready()


@socketio.on('connect')
def handle_connect():
    sid = request.sid
    route = 'connect'

    player_id = request.args.get('player_id')
    player_name = request.args.get('player_name')

    if not player_id or not player_name:
        Log.log(Log.ERROR, f'连接失败: 缺少玩家信息 player_id={player_id}, player_name={player_name}', sid, route)
        return False

    ensure_presence_monitor_started()
    Log.log(Log.BROADCAST, '客户端连接。', sid, route)
    Log.log(Log.INFO, f'新连接玩家信息: ID:{player_id}, 名称:{player_name}', sid, route)

    now = time.time()
    player = players_by_id.get(player_id)

    if player:
        room = get_room_by_player(player)
        old_sid = player.sid

        if old_sid and old_sid != sid and old_sid in online_players:
            emit(
                'session_replaced',
                {
                    'reason': 'new_connection',
                    'message': '该会话已被同一身份的新页面接管，请在最新页面继续操作。',
                },
                room=old_sid,
            )
            if room:
                remove_sid_from_room(room.id, old_sid)
            online_players.pop(old_sid, None)
            if room:
                player.is_online = False
                player.disconnect_deadline_at = now + OFFLINE_GRACE_SECONDS
                if room.game_state == 'playing' and room.game:
                    room.game.paused = True
                    room.game.pause_reason = 'resume_pending'
                emit_room_presence(room)
                if room.game_state == 'playing' and room.game:
                    emit_game_suspended(room, reason='resume_pending')

        player.sid = sid
        player.name = player_name
        online_players[sid] = player

        if not room:
            refresh_player_online_state(player)
        else:
            player.last_heartbeat_at = now
            if not player.disconnect_deadline_at:
                player.disconnect_deadline_at = now + OFFLINE_GRACE_SECONDS

        update_player_to_db(player)
    else:
        player = Player(sid, player_name, player_id)
        player.last_heartbeat_at = now
        players_by_id[player.id] = player
        online_players[sid] = player
        add_player_to_db(player)

    broadcast_rooms_list()


@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    route = 'disconnect'

    player = online_players.pop(sid, None)
    if not player:
        Log.log(Log.ERROR, '未知玩家断开连接', sid, route)
        return

    room = get_room_by_player(player)
    if player.sid == sid:
        player.sid = None

    if room:
        if player.is_online:
            mark_player_offline(player, reason='disconnect', clear_sid=False)
        Log.log(Log.INFO, f'玩家 {player.name} 断开连接，进入保席等待', sid, route)
    else:
        player.is_online = False
        player.last_heartbeat_at = None
        player.disconnect_deadline_at = None
        Log.log(Log.INFO, f'玩家 {player.name} 断开连接', sid, route)


@socketio.on('heartbeat')
def handle_heartbeat(data):
    sid = request.sid
    route = 'heartbeat'
    player = online_players.get(sid)
    if not player:
        return

    room = get_room_by_player(player)
    room_id = str(data.get('room_id') or '')
    if not room or str(room.id) != room_id:
        emit(
            'session_invalidated',
            {
                'reason': 'room_missing',
                'clear_context': True,
                'message': '当前房间或牌局已不存在，请返回大厅。',
            }
        )
        return

    if player.is_online:
        player.last_heartbeat_at = time.time()
        Log.receive(sid, route, data)


@socketio.on('probe_resume_state')
def handle_probe_resume_state(data):
    sid = request.sid
    route = 'probe_resume_state'
    Log.receive(sid, route, data)

    player = online_players.get(sid)
    if not player:
        emit('resume_probe_result', {
            'found': False,
            'can_resume': False,
            'reason': 'player_missing',
        })
        return

    expected_room_id = str((data or {}).get('room_id') or '')
    room = get_room_by_player(player)
    if not room or (expected_room_id and str(room.id) != expected_room_id):
        emit('resume_probe_result', {
            'found': False,
            'can_resume': False,
            'reason': 'room_missing',
        })
        return

    scope = 'game' if room.game_state == 'playing' and room.game else 'room'
    emit('resume_probe_result', {
        'found': True,
        'can_resume': True,
        'room_id': room.id,
        'room_name': room.name,
        'scope': scope,
        'room_status': room.game_state,
        'grace_remaining_seconds': get_grace_remaining_seconds(player),
        'reason': 'resume_available',
    })


@socketio.on('resume_session')
def handle_resume_session(data):
    sid = request.sid
    route = 'resume_session'
    Log.receive(sid, route, data)

    player = online_players.get(sid)
    if not player:
        emit(
            'session_invalidated',
            {
                'reason': 'player_missing',
                'clear_context': True,
                'message': '当前身份已失效，请返回大厅重新进入。',
            }
        )
        return

    expected_room_id = str((data or {}).get('room_id') or '')
    room = get_room_by_player(player)
    if not room or (expected_room_id and str(room.id) != expected_room_id):
        emit(
            'session_invalidated',
            {
                'reason': 'room_missing',
                'clear_context': True,
                'message': '原房间或牌局已不存在。',
            }
        )
        return

    join_room(room.id)
    refresh_player_online_state(player)

    if player.name != request.args.get('player_name'):
        update_player_to_db(player)

    maybe_resume_game(room)
    snapshot = emit_room_presence(room)
    broadcast_rooms_list()

    if room.game_state == 'playing' and room.game:
        emit('game_restore', build_game_restore_payload(room, player))
    else:
        emit('room_info', {
            'success': True,
            'restored': True,
            **snapshot,
        })


@socketio.on('discard_resume_candidate')
def handle_discard_resume_candidate(data):
    sid = request.sid
    route = 'discard_resume_candidate'
    Log.receive(sid, route, data)

    player = online_players.get(sid)
    if not player:
        return

    room = get_room_by_player(player)
    if room:
        reason = 'leave_room'
        if room.game_state == 'playing' and room.game:
            reason = 'abandoned' if count_online_players(room) <= 1 else 'player_left'
        finalize_player_departure(
            player,
            room,
            reason=reason,
            keep_connection=True,
            exclude_sid=sid,
        )

    emit(
        'session_invalidated',
        {
            'reason': 'resume_discarded',
            'clear_context': True,
            'message': '已放弃回归原房间或牌局。',
        }
    )


@socketio.on('probe_room_state')
def handle_probe_room_state(data):
    sid = request.sid
    route = 'probe_room_state'
    Log.receive(sid, route, data)

    player = online_players.get(sid)
    if not player:
        emit(
            'session_invalidated',
            {
                'reason': 'player_missing',
                'clear_context': True,
                'message': '当前身份已失效，请返回大厅。',
            }
        )
        return

    room_id = str((data or {}).get('room_id') or '')
    room = get_room_by_player(player)
    if not room or str(room.id) != room_id:
        emit(
            'session_invalidated',
            {
                'reason': 'room_missing',
                'clear_context': True,
                'message': '原房间或牌局已不存在。',
            }
        )
        return


@socketio.on('change_player_name')
def handle_change_player_name(name):
    sid = request.sid
    route = 'change_player_name'
    Log.receive(sid, route, name)

    player = online_players.get(sid)
    if not player:
        Log.log(Log.ERROR, '玩家不存在', sid, route)
        return

    old_name = player.name
    player.name = name
    update_player_to_db(player)
    Log.log(Log.INFO, f'玩家{old_name}已更名为{player.name}！', sid, route)

    room = get_room_by_player(player)
    if room:
        emit_room_presence(room)
        broadcast_rooms_list()


@socketio.on('get_rooms')
def handle_get_rooms():
    sid = request.sid
    route = 'get_rooms'
    Log.receive(sid, route)
    broadcast_rooms_list()


@socketio.on('create_room')
def handle_create_room(data):
    sid = request.sid
    route = 'create_room'
    Log.receive(sid, route, data)

    player = online_players.get(sid)
    if not player:
        Log.log(Log.ERROR, '玩家不存在', sid, route)
        return

    current_room = get_room_by_player(player)
    if current_room:
        emit('room_created', {'success': False, 'message': '您已在其他房间中'})
        return

    room_name = data.get('name', '欢乐牌局').strip() or '欢乐牌局'
    max_players = int(data.get('max_players', 4))

    room = Room(room_name, max_players)
    room.owner = player
    player_join_room(player, room)
    room.game_state = 'waiting'

    refresh_player_online_state(player)
    join_room(room.id)

    Log.log(Log.INFO, f'玩家 {player.name} 创建房间 {room.id} - {room.name}', sid, route)

    emit('room_created', {
        'success': True,
        'room_id': room.id,
        'room_name': room.name,
        'max_players': room.max_players,
        'owner_id': player.id,
        'owner_name': player.name,
    })
    emit_room_presence(room)
    broadcast_rooms_list()


@socketio.on('join_room')
def handle_join_room(data):
    sid = request.sid
    route = 'join_room'
    Log.receive(sid, route, data)

    player = online_players.get(sid)
    if not player:
        Log.log(Log.ERROR, '玩家不存在', sid, route)
        return

    room_id = data.get('room_id')
    target_room = next((room for room in rooms if str(room.id) == str(room_id)), None)
    if not target_room:
        emit('room_joined', {'success': False, 'message': '房间不存在'})
        return

    current_room = get_room_by_player(player)
    if current_room:
        emit('room_joined', {'success': False, 'message': '您已在其他房间中，请先完成回归或离开'})
        return

    if target_room.game_state != 'waiting':
        emit('room_joined', {'success': False, 'message': '房间已开始游戏，无法加入'})
        return

    if any(not current_player.is_online for current_player in target_room.players):
        emit('room_joined', {'success': False, 'message': '房间有玩家离线重连中，暂时无法加入'})
        return

    if len(target_room.players) >= target_room.max_players:
        emit('room_joined', {'success': False, 'message': '房间已满'})
        return

    player_join_room(player, target_room)
    refresh_player_online_state(player)
    join_room(target_room.id)

    emit_room_presence(target_room)
    emit('room_joined', {
        'success': True,
        'room_id': target_room.id,
        'room_name': target_room.name,
        'max_players': target_room.max_players,
        'owner_id': target_room.owner.id,
        'owner_name': target_room.owner.name,
        'players': room_to_dict(target_room)['players'],
    })

    Log.log(Log.INFO, f'玩家 {player.name} 加入房间 {target_room.id}', sid, route)
    broadcast_rooms_list()


@socketio.on('toggle_ready')
def handle_toggle_ready():
    sid = request.sid
    route = 'toggle_ready'
    Log.receive(sid, route)

    player = online_players.get(sid)
    if not player:
        return

    room = get_room_by_player(player)
    if not room:
        return

    if room.game_state != 'waiting':
        emit('error', {'message': '游戏已经开始，不能修改准备状态'})
        return

    if not player.is_online:
        emit('error', {'message': '当前处于离线回归状态，请先恢复会话'})
        return

    player.ready = not player.ready
    Log.log(Log.INFO, f'玩家 {player.name} 准备状态: {player.ready}', sid, route)
    emit_room_presence(room)


@socketio.on('start_game')
def handle_start_game():
    sid = request.sid
    route = 'start_game'
    Log.receive(sid, route)

    player = online_players.get(sid)
    if not player:
        return

    room = get_room_by_player(player)
    if not room:
        emit('error', {'message': '您不在任何房间'})
        return

    if room.owner != player:
        emit('error', {'message': '只有房主可以开始游戏'})
        return

    if len(room.players) < 2:
        emit('error', {'message': '人数不足2人'})
        return

    if any(not current_player.is_online for current_player in room.players):
        emit('error', {'message': '有玩家离线重连中，暂时不能开始'})
        return

    other_players = [current_player for current_player in room.players if current_player != player]
    if not all(current_player.ready for current_player in other_players):
        emit('error', {'message': '还有玩家未准备'})
        return

    if not player.ready:
        player.ready = True
        Log.log(Log.INFO, f'房主 {player.name} 点击开始时自动准备', sid, route)

    if room.game and not room.game.game_over:
        emit('error', {'message': '游戏已在进行中'})
        return

    room.game = Game(room)
    first_player = room.game.start()
    if not first_player:
        room.game = None
        emit('error', {'message': '游戏启动失败'})
        return

    room.game_state = 'playing'

    for current_player in room.players:
        socketio.emit(
            'game_start',
            {
                'hand': serialize_cards(current_player.hand),
                'first_player': {'id': first_player.id, 'name': first_player.name},
                'room': room_to_dict(room),
            },
            room=current_player.sid,
        )

    Log.log(Log.INFO, f'房间 {room.id} 游戏开始，先手玩家 {first_player.name}', sid, route)
    broadcast_rooms_list()


@socketio.on('leave_room')
def handle_leave_room():
    sid = request.sid
    route = 'leave_room'
    Log.receive(sid, route)

    player = online_players.get(sid)
    if not player:
        return

    room = get_room_by_player(player)
    if not room:
        emit('error', {'message': '您不在任何房间'})
        return

    room_id = room.id
    reason = 'leave_room'
    if room.game_state == 'playing' and room.game:
        reason = 'abandoned' if count_online_players(room) <= 1 else 'player_left'

    finalize_player_departure(
        player,
        room,
        reason=reason,
        keep_connection=True,
        exclude_sid=sid,
    )
    emit('leave_room_success', {'room_id': room_id})


@socketio.on('send_chat')
def handle_send_chat(data):
    sid = request.sid
    route = 'send_chat'
    Log.receive(sid, route, data)

    player = online_players.get(sid)
    if not player:
        return

    room = get_room_by_player(player)
    if not room:
        return

    message = data.get('message', '').strip()
    if not message:
        return

    socketio.emit(
        'chat_message',
        {
            'sender_name': player.name,
            'message': message,
            'timestamp': int(time.time()),
        },
        room=room.id,
    )


@socketio.on('get_room_info')
def handle_get_room_info(data):
    sid = request.sid
    route = 'get_room_info'
    Log.receive(sid, route, data)

    player = online_players.get(sid)
    if not player:
        return

    room_id = data.get('room_id')
    target_room = next((room for room in rooms if str(room.id) == str(room_id)), None)
    if not target_room:
        emit('room_info', {'success': False, 'message': '房间不存在'})
        return
    if player not in target_room.players:
        emit(
            'room_info',
            {
                'success': False,
                'message': '您已不在该房间中',
            }
        )
        return

    emit('room_info', {
        'success': True,
        **room_to_dict(target_room),
    })


@socketio.on('play_cards')
def handle_play_cards(data):
    sid = request.sid
    route = 'play_cards'
    Log.receive(sid, route, data)

    player = online_players.get(sid)
    if not player:
        return

    room = get_room_by_player(player)
    if not room or not room.game:
        emit('play_cards_result', {'success': False, 'message': '游戏未开始'})
        return

    game = room.game
    if game.paused:
        emit('play_cards_result', {'success': False, 'message': '牌局已暂停，等待玩家重连'})
        return

    if game.current_player != player:
        emit('play_cards_result', {'success': False, 'message': '现在不是您的回合'})
        return

    cards_to_play = []
    for card_info in data:
        index = card_info['index']
        form = card_info['form']
        if index < 0 or index >= len(player.hand):
            emit('play_cards_result', {'success': False, 'message': f'索引 {index} 无效'})
            return
        card = player.hand[index]
        if card.form != form:
            emit('play_cards_result', {'success': False, 'message': f'卡牌 {form} 不匹配'})
            return
        cards_to_play.append(card)

    success, message, played_cards = game.play(player, cards_to_play)
    if not success:
        emit('play_cards_result', {'success': False, 'message': message or '出牌不符合规则'})
        return

    emit('play_cards_result', {'success': True, 'cards': serialize_cards(played_cards)})
    socketio.emit(
        'opponent_played',
        {
            'player_name': player.name,
            'cards': serialize_cards(played_cards),
        },
        room=room.id,
        skip_sid=sid,
    )

    if player.count == 0:
        finish_game(room, player)
        return

    round_snapshot = game.check_round_end()
    if round_snapshot:
        socketio.emit('round_end', {
            'winner': round_snapshot['winner'].id,
            'winner_name': round_snapshot['winner'].name,
            'loot': round_snapshot['loot'],
            'round_cards': [str(card) for card in round_snapshot['round_cards']],
        }, room=room.id)

        for current_player in room.players:
            if game.check_need_redraw(current_player):
                redraw_success, redraw_cards = game.redraw(current_player)
                if redraw_success:
                    socketio.emit('draw_cards', {
                        'cards': serialize_cards(redraw_cards),
                    }, room=current_player.sid)

        socketio.emit('new_round', {
            'first_player': round_snapshot['next_first_player'].id,
            'first_player_name': round_snapshot['next_first_player'].name,
        }, room=room.id)
    else:
        socketio.emit('turn_changed', {'next_player': game.current_player.to_dict()}, room=room.id)


@socketio.on('pass_turn')
def handle_pass_turn():
    sid = request.sid
    route = 'pass_turn'
    Log.receive(sid, route)

    player = online_players.get(sid)
    if not player:
        return

    room = get_room_by_player(player)
    if not room or not room.game:
        emit('error', {'message': '游戏未开始'})
        return

    game = room.game
    if game.paused:
        emit('error', {'message': '牌局已暂停，等待玩家重连'})
        return

    if game.current_player != player:
        emit('error', {'message': '不是您的回合'})
        return

    success, message = game.pass_turn(player)
    if not success:
        emit('error', {'message': message or '当前不能过牌'})
        return

    socketio.emit('player_passed', {'player_name': player.name}, room=room.id)

    round_snapshot = game.check_round_end()
    if round_snapshot:
        socketio.emit('round_end', {
            'winner': round_snapshot['winner'].id,
            'winner_name': round_snapshot['winner'].name,
            'loot': round_snapshot['loot'],
            'round_cards': [str(card) for card in round_snapshot['round_cards']],
        }, room=room.id)

        for current_player in room.players:
            if game.check_need_redraw(current_player):
                redraw_success, redraw_cards = game.redraw(current_player)
                if redraw_success:
                    socketio.emit('draw_cards', {
                        'cards': serialize_cards(redraw_cards),
                    }, room=current_player.sid)

        socketio.emit('new_round', {
            'first_player': round_snapshot['next_first_player'].id,
            'first_player_name': round_snapshot['next_first_player'].name,
        }, room=room.id)
    else:
        socketio.emit('turn_changed', {'next_player': game.current_player.to_dict()}, room=room.id)


if __name__ == '__main__':
    host = os.environ.get('HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', '5000'))
    socketio.run(
        app,
        host=host,
        port=port,
        debug=True,
        use_reloader=False,
        allow_unsafe_werkzeug=True,
    )
