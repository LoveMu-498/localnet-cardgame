class Player:
    _next_id = 1001
    def __init__(self, sid, name, player_id=None):
        self.sid = sid
        self.name = name
        self.id = player_id if player_id else Player._next_id; Player._next_id += 1
        self.ready = False
        self.hand = []
        self.loot = 0  # 战利品数量
        self.score = 0  # 最终分数
        self.is_online = True
        self.last_heartbeat_at = None
        self.disconnect_deadline_at = None

    def to_dict(self):
        """返回玩家信息（用于前端）"""
        return {
            "id": self.id,
            "name": self.name,
            "ready": self.ready,
            "hand_count": len(self.hand) if self.hand else 0,
            "loot": self.loot,
            "is_online": self.is_online
        }


    def __repr__(self):
        return self.name

    def __str__(self):
        return self.name

    @property
    def count(self):
        return len(self.hand)

    def add_cards(self, cards):
        self.hand.extend(cards)

    def remove_cards(self, cards):
        for card in cards:
            if card in self.hand:
                self.hand.remove(card)
        return True

    def sort_hand(self):
        return self.hand.sort(key=lambda card:card.value, reverse=True)


    def has_cards(self, cards):
        """检查是否拥有这些牌"""
        temp_hand = self.hand.copy()
        for card in cards:
            if card in temp_hand:
                temp_hand.remove(card)
            else:
                return False
        return True

    def clear_hand(self):
        """清空手牌"""
        self.hand = []

