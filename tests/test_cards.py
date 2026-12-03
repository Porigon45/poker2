import itertools
import random
import unittest
from collections import Counter
from poker.cards import evaluate


def cards(text):
    return ["23456789TJQKA".index(c[0]) + "cdhs".index(c[1]) * 13 for c in text.split()]


def reference_five(hand):
    """Independent five-card evaluator used to check best-seven selection."""
    ranks = sorted((c % 13 + 2 for c in hand), reverse=True)
    grouped = sorted(((count, rank) for rank, count in Counter(ranks).items()), reverse=True)
    unique = sorted(set(ranks))
    high = 5 if unique == [2,3,4,5,14] else max(unique) if len(unique) == 5 and max(unique) - min(unique) == 4 else 0
    flush = len({c // 13 for c in hand}) == 1
    pattern = [count for count, _ in grouped]
    ordered = [rank for _, rank in grouped]
    if flush and high: return (8, high)
    if pattern == [4,1]: return (7, *ordered)
    if pattern == [3,2]: return (6, *ordered)
    if flush: return (5, *ranks)
    if high: return (4, high)
    if pattern == [3,1,1]: return (3, *ordered)
    if pattern == [2,2,1]: return (2, *ordered)
    if pattern == [2,1,1,1]: return (1, *ordered)
    return (0, *ranks)


class CardsTests(unittest.TestCase):
    def test_categories(self):
        hands = ["Ac Jd 8h 5s 2c", "Ac Ad 8h 5s 2c", "Ac Ad 8h 8s 2c",
                 "Ac Ad Ah 5s 2c", "Ac 2d 3h 4s 5c", "Ac Jc 8c 5c 2c",
                 "Ac Ad Ah 5s 5c", "Ac Ad Ah As 2c", "9c Tc Jc Qc Kc"]
        for category, hand in enumerate(hands):
            self.assertEqual(evaluate(cards(hand))[0], category)

    def test_wheel_kickers_and_board_tie(self):
        self.assertLess(evaluate(cards("Ac 2d 3h 4s 5c")), evaluate(cards("2c 3d 4h 5s 6c")))
        board = cards("Ac Kc Qc Jc Tc")
        self.assertEqual(evaluate(board + cards("2h 3h")), evaluate(board + cards("9d 9s")))
        self.assertGreater(evaluate(cards("Ac Ad Kh Qs Jc")), evaluate(cards("Ah As Kc Qd Tc")))

    def test_two_trips_full_house(self):
        self.assertEqual(evaluate(cards("Ac Ad Ah Kc Kd Kh 2s")), (6,14,13))

    def test_random_best_seven_against_independent_reference(self):
        rng = random.Random(1701)
        for _ in range(1000):
            hand = rng.sample(range(52), 7)
            self.assertEqual(evaluate(hand), max(reference_five(combo) for combo in itertools.combinations(hand, 5)))

    def test_invalid_cards(self):
        for hand in ([0,0,1,2,3], [0,1,2,3], [0,1,2,3,52]):
            with self.assertRaises(ValueError): evaluate(hand)
