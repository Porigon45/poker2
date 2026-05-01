import random
from collections import Counter
from enum import Enum, auto


class HandRank(Enum):
    HIGH_CARD = auto()
    ONE_PAIR = auto()
    TWO_PAIR = auto()
    THREE_OF_A_KIND = auto()
    STRAIGHT = auto()
    FLUSH = auto()
    FULL_HOUSE = auto()
    FOUR_OF_A_KIND = auto()
    STRAIGHT_FLUSH = auto()
    ROYAL_STRAIGHT_FLUSH = auto()


def card_to_rank(card: int) -> int:
    return (card - 1) % 13 + 1


def card_to_suit(card: int) -> int:
    return (card - 1) // 13


def is_straight(ranks: list[int]) -> bool:
    unique_ranks = sorted(set(ranks))
    if len(unique_ranks) != 5:
        return False
    if unique_ranks == [1, 2, 3, 4, 5]:
        return True
    if unique_ranks == [1, 10, 11, 12, 13]:
        return True
    return all(unique_ranks[i] + 1 == unique_ranks[i + 1] for i in range(4))


def evaluate_hand(cards: list[int]) -> HandRank:
    if len(cards) != 5:
        raise ValueError("cards must contain exactly 5 cards")

    ranks = [card_to_rank(card) for card in cards]
    suits = [card_to_suit(card) for card in cards]

    rank_counts = Counter(ranks)
    count_pattern = sorted(rank_counts.values(), reverse=True)

    flush = len(set(suits)) == 1
    straight = is_straight(ranks)

    if flush and sorted(set(ranks)) == [1, 10, 11, 12, 13]:
        return HandRank.ROYAL_STRAIGHT_FLUSH
    if flush and straight:
        return HandRank.STRAIGHT_FLUSH
    if count_pattern == [4, 1]:
        return HandRank.FOUR_OF_A_KIND
    if count_pattern == [3, 2]:
        return HandRank.FULL_HOUSE
    if flush:
        return HandRank.FLUSH
    if straight:
        return HandRank.STRAIGHT
    if count_pattern == [3, 1, 1]:
        return HandRank.THREE_OF_A_KIND
    if count_pattern == [2, 2, 1]:
        return HandRank.TWO_PAIR
    if count_pattern == [2, 1, 1, 1]:
        return HandRank.ONE_PAIR
    return HandRank.HIGH_CARD


def get_board(deck: list[int]) -> list[int]:
    if len(deck) < 5:
        raise ValueError("deck must contain at least 5 cards")
    return deck[:5]


def get_burned_board(deck: list[int]) -> list[int]:
    if len(deck) < 8:
        raise ValueError("deck must contain at least 8 cards")
    picked_indexes = [1, 2, 3, 5, 7]  # 2nd,3rd,4th,6th,8th
    return [deck[i] for i in picked_indexes]


def _sample_by_weights(values: list[int], weights: list[int]) -> int:
    return random.choices(values, weights=weights, k=1)[0]


def hindu_shuffle(deck: list[int], count: int) -> list[int]:
    if len(deck) != 52:
        raise ValueError("hindu_shuffle expects exactly 52 cards")
    if count < 0:
        raise ValueError("count must be non-negative")

    shuffled_deck = deck[:]
    for _ in range(count):
        n1 = _sample_by_weights(
            values=[9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20],
            weights=[1, 5, 8, 25, 18, 15, 10, 8, 6, 2, 1, 1],
        )
        n2 = _sample_by_weights(
            values=[5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16],
            weights=[1, 1, 1, 1, 2, 6, 14, 16, 18, 20, 16, 4],
        )

        packet1 = shuffled_deck[:n1]
        remaining = shuffled_deck[n1:]
        packet3 = remaining[:n2]
        packet2 = remaining[n2:]

        shuffled_deck = packet3 + packet2 + packet1

    return shuffled_deck


def main() -> None:
    deck = list(range(1, 53))
    random.shuffle(deck)

    board_counter: Counter[HandRank] = Counter()
    burned_board_counter: Counter[HandRank] = Counter()

    for _ in range(100):
        board = get_board(deck)
        burned_board = get_burned_board(deck)

        board_counter[evaluate_hand(board)] += 1
        burned_board_counter[evaluate_hand(burned_board)] += 1

        deck = hindu_shuffle(deck, 5)

    print("board stats")
    for rank in HandRank:
        print(f"{rank.name}: {board_counter[rank]}")

    print("\nburned_board stats")
    for rank in HandRank:
        print(f"{rank.name}: {burned_board_counter[rank]}")


if __name__ == "__main__":
    main()
