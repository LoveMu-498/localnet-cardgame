# room_manager.py
import random
import string

# 存储所有房间，元素为房间对象
rooms = []


def generate_room_id():
    """生成固定 4 位数字房间号，保证在当前 rooms 中唯一。"""
    existing_ids = {room.id for room in rooms}
    while True:
        room_id = ''.join(random.choices(string.digits, k=4))
        if room_id not in existing_ids:
            return room_id


class Room:
    def __init__(self, name, max_players=4):
        self.id = generate_room_id()
        self.players = []  # 玩家列表，元素为 Player 对象
        self.game_state = "waiting"
        self.owner = None
        self.game = None
        self.max_players = max_players
        self.name = name
        rooms.append(self)

    def to_dict(self):
        """返回给前端的房间信息。"""
        return {
            "room_id": self.id,
            "room_name": self.name,
            "players": [p.to_dict() for p in self.players],
            "game_state": self.game_state,
            "owner_id": self.owner.id if self.owner else None,
            "players_num": len(self.players),
        }

    def to_public_list(self):
        """返回大厅显示的房间信息。"""
        return {
            "room_id": self.id,
            "room_name": self.name,
            "player_count": len(self.players),
            "max_players": self.max_players,
            "owner_name": self.owner.name if self.owner else "无",
        }

    @staticmethod
    def broadcast_rooms_list(socketio):
        """向所有客户端广播当前未满且未开局的房间列表。"""
        rooms_list = [
            room.to_public_list()
            for room in rooms
            if room.game_state == "waiting" and len(room.players) < room.max_players
        ]
        socketio.emit('rooms_list', rooms_list)

    def player_left(self, player):
        """保留兼容接口，返回玩家是否成功离开房间。"""
        if player not in self.players:
            return False
        self.players.remove(player)
        if self.owner == player:
            self.owner = self.players[0] if self.players else None
        return True
