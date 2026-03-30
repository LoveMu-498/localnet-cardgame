import random

# 点数顺序（从大到小）
RANK_ORDER = ['大王', '小王', 'J', 'A', '8', '7', '9', '5', '4', '3', '2', 'K', 'Q', '10', '6']
# 花色顺序
SUIT_ORDER = ['♠', '♣', '♥', '♦']
# 牌型顺序 jilibala > bomb > other
PATTERN_ORDER = ["JILIBALA", "BOMB", "TRIPLE", "PAIR", "SINGLE"]

JILIBALA_RANK = ['J', 'A', '8', '7']

RANK_VALUE_MAP = {key : (len(RANK_ORDER) - i) * 10 for i, key in enumerate(RANK_ORDER)}
SUIT_VALUE_MAP = {key : len(SUIT_ORDER) - i for i, key in enumerate(SUIT_ORDER)}


class Card :
    def __init__(self, suit, rank) :
        self.suit = suit
        self.rank = rank
        self.is_joker = rank in ['大王', '小王']
        self.form = f'{self.suit or ""}{self.rank}'

    def __str__(self) :
        return self.form

    def __repr__(self) :
        return self.form

    def to_dict(self) :
        return {'suit' : self.suit, 'rank' : self.rank, 'color' : self.color, 'value' : self.value}

    @property
    def rank_value(self) :
        return RANK_VALUE_MAP[self.rank]

    @property
    def suit_value(self) :
        return SUIT_VALUE_MAP[self.suit] if not self.is_joker else 0

    @property
    def value(self) :
        return self.suit_value + self.rank_value

    @property
    def color(self) :
        return 'red' if self.rank == "大王" or self.suit in ['♥', '♦'] else "black"

    def compare_to(self, other) :
        return self.value > other.value


class CardPattern :
    SINGLE = "单张"
    PAIR = "对子"
    TRIPLE = "三张"
    BOMB = "炸弹"
    JILIBALA = "叽哩吧啦"

    SAME_COLOR = "同色"
    FAKE_SAME_COLOR = "伪同色"
    SAME_SUIT = "同花"
    FAKE_SAME_SUIT = "伪同花"
    NORMAL = "杂色"
    FAKE_NORMAL = "伪杂色"

    SUIT_PATTERTN = {
        NORMAL : 1
    }

    @staticmethod
    def get_wild_cards_count(cards) :
        """List[Card,...] -> int """
        if not cards :
            return 0
        return len([c for c in cards if c.is_joker])

    @staticmethod
    def get_suit_pattern(cards) :
        """List[Card,...] -> str """
        if not cards :
            return ""

        card_count = len(cards)
        normal_cards = [card for card in cards if not card.is_joker]

        suit_value_count = len(set([c.suit for c in normal_cards]))
        color_count = len(set([c.color for c in normal_cards]))
        wild_card_count = CardPattern.get_wild_cards_count(cards)

        if card_count == 1 :
            if not normal_cards:
                return "JOKER"
            return normal_cards[0].suit
        if not normal_cards :
            return CardPattern.FAKE_SAME_SUIT
        if wild_card_count >= 1 :
            if suit_value_count == 1 :
                return CardPattern.FAKE_SAME_SUIT
            elif suit_value_count > 1 and color_count == 1 :
                return CardPattern.FAKE_SAME_COLOR
            else :
                return CardPattern.FAKE_NORMAL
        if suit_value_count == 1 :
            return CardPattern.SAME_SUIT
        elif suit_value_count > 1 and color_count == 1 :
            return CardPattern.SAME_COLOR
        else :
            return CardPattern.NORMAL

    @staticmethod
    def get_rank_pattern(cards) :
        """List -> (rank_pattern,rank_value)"""
        if not cards :
            return "", 0

        normal_cards = [card for card in cards if not card.is_joker]
        normal_rank = [c.rank for c in normal_cards]
        rank_value_count = {}
        card_count = len(cards)
        wild_card_count = len([c for c in cards if c.is_joker])

        if normal_cards :
            for card in normal_cards :
                rank_value_count[card.rank_value] = rank_value_count.get(card.rank_value, 0) + 1

        if card_count == 1 :
            return CardPattern.SINGLE, cards[0].rank_value

        if card_count == 2 :
            if wild_card_count == 2 :
                return CardPattern.PAIR, 150
            if wild_card_count == 1 :
                return CardPattern.PAIR, normal_cards[0].rank_value
            if len(rank_value_count) == 1 :
                return CardPattern.PAIR, cards[0].rank_value
            return "", 0

        if card_count == 3 :
            if wild_card_count == 3 :
                return CardPattern.TRIPLE, 150
            if wild_card_count == 2 :
                return CardPattern.TRIPLE, normal_cards[0].rank_value
            if len(rank_value_count) == 1 :
                return CardPattern.TRIPLE, normal_cards[0].rank_value
            return "", 0

        if card_count == 4 :
            if wild_card_count == 4 :
                return CardPattern.JILIBALA, 200000
            if wild_card_count == 3 :
                if normal_cards[0].rank in JILIBALA_RANK :
                    return CardPattern.JILIBALA, 200000
                return CardPattern.BOMB, normal_cards[0].rank_value * 1000 + 1000
            if wild_card_count == 2 :

                if all(x.rank in JILIBALA_RANK for x in normal_cards) and len(set(normal_rank)) == 2 :
                    return CardPattern.JILIBALA, 200000
                if len(rank_value_count) == 1 :
                    return CardPattern.BOMB, normal_cards[0].rank_value * 1000 + 1000
                return "", 0
            if wild_card_count == 1 :
                if all(x.rank in JILIBALA_RANK for x in normal_cards) and len(set(normal_rank)) == 3 :
                    return CardPattern.JILIBALA, 200000
                if len(rank_value_count) == 1 :
                    return CardPattern.BOMB, normal_cards[0].rank_value * 1000 + 1000
                return "",
            if all(x.rank in JILIBALA_RANK for x in normal_cards) and len(set(normal_rank)) == 4 :
                return CardPattern.JILIBALA, 200000
            if len(rank_value_count) == 1 :
                return CardPattern.BOMB, normal_cards[0].rank_value * 1000 + 1000

    @staticmethod
    def get_cards_value(cards) :
        """ List[Card,...] -> int
        返回牌的组合总值，用于比较大小
        """
        rank_pattern, rank_value = CardPattern.get_rank_pattern(cards)
        suit_pattern = CardPattern.get_suit_pattern(cards)

        # 如果有无效牌型，返回0
        if not rank_pattern or rank_value == 0 or not suit_pattern :
            return 0

        if rank_pattern == CardPattern.SINGLE :
            return cards[0].value

        SUIT_PATTERN_WEIGHT = {
            CardPattern.FAKE_NORMAL : 1,  # "伪杂色"
            CardPattern.NORMAL : 2,  # "杂色"
            CardPattern.FAKE_SAME_COLOR : 3,  # "伪同色"
            CardPattern.SAME_COLOR : 4,  # "同色"
            CardPattern.FAKE_SAME_SUIT : 5,  # "伪同花"
            CardPattern.SAME_SUIT : 6  # "同花"
        }

        suit_value = SUIT_PATTERN_WEIGHT.get(suit_pattern, 0)

        # 组合总值：rank_value 占高位，suit_value 占低位
        # 这样先比牌型和点数，再比花色模式
        return rank_value + suit_value

    @staticmethod
    def can_beat(last_hand, current_hand) :
        """List[Card,...], List[Card,...] -> bool"""
        if not last_hand :
            return True
        if not current_hand :
            raise ValueError('current_hand is None')

        last_pattern, last_rank_value = CardPattern.get_rank_pattern(last_hand)
        current_pattern, current_rank_value = CardPattern.get_rank_pattern(current_hand)
        last_value, current_value = CardPattern.get_cards_value(last_hand), CardPattern.get_cards_value(current_hand)

        # print(f"DEBUG: last_pattern={last_pattern}, last_rank_value={last_rank_value}, last_value={last_value}")
        # print(
        #     f"DEBUG: current_pattern={current_pattern}, current_rank_value={current_rank_value}, current_value={current_value}")
        # print(f"DEBUG: comparing {current_value} > {last_value} = {current_value > last_value}")

        if current_pattern == CardPattern.JILIBALA :
            if last_pattern != CardPattern.JILIBALA :
                return True
            return current_value > last_value

        if current_pattern == CardPattern.BOMB :
            if last_pattern == CardPattern.JILIBALA :
                return False
            if last_pattern == CardPattern.BOMB :
                return current_value > last_value
            return True

        if current_pattern != last_pattern :
            print('牌型不一致')
            return False

        return current_value > last_value


class Deck :
    """牌堆"""

    def __init__(self, deck_nums=1) :
        self.num_decks = deck_nums
        self.cards = []
        self.init_deck()

    def init_deck(self) :
        """初始化牌堆"""
        self.cards = []
        for _ in range(self.num_decks) :
            # 添加普通牌
            for suit in SUIT_ORDER :
                for rank in RANK_ORDER[2 :] :  # 跳过大小王
                    self.cards.append(Card(suit, rank))
            # 添加大小王
            self.cards.append(Card(None, '大王'))
            self.cards.append(Card(None, '小王'))

    def shuffle(self) :
        """洗牌"""
        random.shuffle(self.cards)

    def draw(self, count=1) :
        """抽指定数量的牌"""
        drawn = []
        for _ in range(count) :
            if self.cards :
                drawn.append(self.cards.pop())
            else :
                break
        return drawn


    @property
    def cards_count(self) :
        return len(self.cards)
