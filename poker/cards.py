"""Card comparison. Cards are 0..51, with ranks 2..A in each suit."""
from collections import Counter

SUITS = "♣♦♥♠"
RANKS = "23456789TJQKA"
HAND_NAMES = ["ハイカード", "ワンペア", "ツーペア", "スリーカード", "ストレート",
              "フラッシュ", "フルハウス", "フォーカード", "ストレートフラッシュ"]


def card_text(card):
    return RANKS[card % 13] + SUITS[card // 13]


def straight_high(ranks):
    ranks = set(ranks)
    if 14 in ranks:
        ranks.add(1)
    for high in range(14, 4, -1):
        if all(rank in ranks for rank in range(high - 4, high + 1)):
            return high
    return 0


def evaluate(cards):
    """Return a lexicographically comparable best-five score from 5..7 cards."""
    if not 5 <= len(cards) <= 7 or len(set(cards)) != len(cards):
        raise ValueError("5〜7枚の重複しないカードが必要です")
    if any(type(c) is not int or not 0 <= c < 52 for c in cards):
        raise ValueError("カードの値が不正です")
    ranks = [c % 13 + 2 for c in cards]
    counts = Counter(ranks)
    ordered = sorted(counts, reverse=True)
    flush = next(([c % 13 + 2 for c in cards if c // 13 == suit]
                  for suit in range(4) if sum(c // 13 == suit for c in cards) >= 5), None)
    if flush and (high := straight_high(flush)):
        return (8, high)
    quads = sorted((r for r in counts if counts[r] == 4), reverse=True)
    if quads:
        return (7, quads[0], max(r for r in ordered if r != quads[0]))
    trips = sorted((r for r in counts if counts[r] >= 3), reverse=True)
    if trips:
        pairs = sorted((r for r in counts if r != trips[0] and counts[r] >= 2), reverse=True)
        if pairs:
            return (6, trips[0], pairs[0])
    if flush:
        return (5, *sorted(flush, reverse=True)[:5])
    if high := straight_high(ranks):
        return (4, high)
    if trips:
        return (3, trips[0], *[r for r in ordered if r != trips[0]][:2])
    pairs = sorted((r for r in counts if counts[r] >= 2), reverse=True)
    if len(pairs) >= 2:
        return (2, pairs[0], pairs[1], max(r for r in ordered if r not in pairs[:2]))
    if pairs:
        return (1, pairs[0], *[r for r in ordered if r != pairs[0]][:3])
    return (0, *ordered[:5])


def hand_name(cards):
    return HAND_NAMES[evaluate(cards)[0]] if len(cards) >= 5 else "配札待ち"
