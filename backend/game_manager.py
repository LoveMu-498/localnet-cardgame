# game_manager.py
import random

from card import Deck, CardPattern
from log import Log


class Game:
    """一局游戏的完整状态。"""

    def __init__(self, room):
        self.room = room
        self.room_id = room.id
        self.players = room.players  # 与 room.players 指向同一列表

        self.deck = None
        self.current_player = None
        self.last_play = {}
        self.round_cards = []
        self.game_over = False
        self.pass_count = 0
        self.paused = False
        self.pause_reason = None

    def init_player(self):
        for player in self.players:
            player.clear_hand()
            player.loot = 0
            player.score = 0

    def start(self, deck_nums=1):
        """:return: Player | None"""
        self.init_player()
        self.last_play = {}
        self.round_cards = []
        self.pass_count = 0
        self.game_over = False
        self.paused = False
        self.pause_reason = None

        if len(self.players) < 2:
            Log.log(Log.ERROR, '人数不足，无法开始游戏')
            return None

        Log.log(Log.INFO, '---游戏开始---')
        self.deck = Deck(deck_nums)
        self.deck.shuffle()

        for player in self.players:
            player.add_cards(self.deck.draw(7))
            player.sort_hand()

        Log.log(Log.INFO, f'---发牌完成，牌库剩余{self.deck.cards_count}张---')

        self.current_player = random.choice(self.players)
        Log.log(Log.INFO, f'---先手玩家为{self.current_player.name}---')
        return self.current_player

    def play(self, player, cards):
        """执行一次有效出牌。"""
        if self.game_over:
            return False, '游戏已结束', []
        if self.paused:
            return False, '牌局已暂停，等待玩家重连', []
        if self.current_player != player:
            return False, '现在不是你的回合', []
        if not player.has_cards(cards):
            return False, '选中的牌组不存在于玩家手牌', []

        rank_pattern, _ = CardPattern.get_rank_pattern(cards)
        if not rank_pattern:
            return False, '无效牌型', []

        if self.last_play and not CardPattern.can_beat(self.last_play['cards'], cards):
            return False, '打不过上一手牌', []

        played_cards = list(cards)
        cards_str = ' '.join(str(card) for card in played_cards)
        Log.log(Log.SUCCESS, f'出牌成功，所出的牌为 {cards_str}')

        player.remove_cards(played_cards)
        self.round_cards.extend(played_cards)
        self.pass_count = 0

        pattern, _ = CardPattern.get_rank_pattern(played_cards)
        value = CardPattern.get_cards_value(played_cards)
        self.last_play = {
            'player': player,
            'cards': played_cards,
            'pattern': pattern,
            'value': value,
        }

        self.current_player = self.next_player()
        return True, '', played_cards

    def next_player(self):
        if not self.players:
            self.current_player = None
            return None

        current_player_idx = self.players.index(self.current_player)
        next_player_idx = (current_player_idx + 1) % len(self.players)
        self.current_player = self.players[next_player_idx]
        return self.current_player

    def pass_turn(self, player):
        """执行一次过牌。"""
        if self.game_over:
            return False, '游戏已结束'
        if self.paused:
            return False, '牌局已暂停，等待玩家重连'
        if self.current_player != player:
            return False, '不是您的回合'
        if not self.last_play:
            return False, '本轮首位玩家不能过牌'

        self.pass_count += 1
        Log.log(Log.INFO, f'{player.name} 选择了过牌')
        self.current_player = self.next_player()
        return True, ''

    def check_round_end(self):
        """返回结算快照；若未结束则返回 None。"""
        if self.pass_count < len(self.players) - 1 or not self.last_play:
            return None

        Log.log(Log.INFO, '---当前小轮结束，开始小轮结算---')
        round_winner = self.last_play['player']
        round_cards_snapshot = list(self.round_cards)
        round_loot = len(round_cards_snapshot)
        round_winner.loot += round_loot

        snapshot = {
            'winner': round_winner,
            'loot': round_loot,
            'round_cards': round_cards_snapshot,
            'next_first_player': round_winner,
        }

        self.pass_count = 0
        self.current_player = round_winner
        self.last_play = {}
        self.round_cards = []

        Log.log(Log.INFO, f'小轮结算：{round_winner.name} 获得 {round_loot} 张战利品')
        return snapshot

    def check_need_redraw(self, player):
        if not self.deck or self.deck.cards_count <= 0:
            return False
        return 0 <= player.count < 7

    def redraw(self, player):
        if not self.check_need_redraw(player):
            return False, []

        need_num = 7 - player.count
        redraw_count = min(self.deck.cards_count, need_num)
        redraw_cards = self.deck.draw(redraw_count)
        player.add_cards(redraw_cards)
        player.sort_hand()
        Log.log(Log.INFO, f'玩家{player.name}补牌完成，牌库剩余{self.deck.cards_count}张。')
        return True, redraw_cards

    def end_game(self, winner, reason='normal'):
        """统一处理牌局结束和房间状态回退。"""
        if self.game_over:
            return {
                'winner': winner,
                'reason': reason,
                'room_id': self.room_id,
                'remaining_cards': 0,
            }

        remaining_cards = 0
        if winner and winner in self.players:
            remaining_cards = len(self.round_cards)
            for player in self.players:
                if player is not winner:
                    remaining_cards += player.count
            winner.loot += remaining_cards

        for player in self.players:
            player.score = player.loot if winner else 0
            if not winner:
                player.loot = 0
            player.ready = False
            player.clear_hand()

        self.game_over = True
        self.last_play = {}
        self.round_cards = []
        self.pass_count = 0
        self.current_player = None
        self.paused = False
        self.pause_reason = None

        self.room.game = None
        self.room.game_state = 'waiting'

        return {
            'winner': winner,
            'reason': reason,
            'room_id': self.room_id,
            'remaining_cards': remaining_cards,
        }
