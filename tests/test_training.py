import random
import unittest
from unittest.mock import patch
from poker.engine import Game
from poker.training import start_postflop
from poker.bots import choose_action


class TrainingTests(unittest.TestCase):
    def test_generated_hands_are_live_private_and_all_positions_rotate(self):
        rng = random.Random(625)
        previous = Game()
        positions = set()
        with patch("poker.engine.random.SystemRandom", return_value=rng):
            for i in range(48):
                g = start_postflop(previous,rng)
                positions.add(g.position(0))
                self.assertEqual(g.hand_number,i+1)
                self.assertEqual(g.street,1)
                self.assertEqual(len(g.board),3)
                self.assertFalse(g.players[0].folded)
                self.assertFalse(g.done)
                self.assertTrue(2 <= sum(not p.folded for p in g.players) <= 3)
                self.assertTrue(all(p.stack > 0 for p in g.players if not p.folded))
                self.assertEqual(g.hero_start,200)
                self.assertEqual(sum(p.stack for p in g.players)+g.pot,1200)
                snap = g.snapshot()
                self.assertTrue(all(not p["hole"] for p in snap["players"][1:]))
                self.assertTrue(all("decision" not in h for h in snap["history"]))
                self.assertTrue(all(h.get("automatic") for h in g.history if h["action"] not in ("SB","BB")))
                # Finish using the real policy; chip conservation includes payouts.
                for _ in range(150):
                    if g.done: break
                    seat = g.actor
                    action,target,decision = choose_action(g.public_for_bot(seat),rng)
                    g.act(seat,action,target,decision)
                self.assertTrue(g.done)
                self.assertEqual(sum(p.stack for p in g.players),1200)
                previous = g
        self.assertEqual(positions,{"BTN","SB","BB","UTG","HJ","CO"})

    def test_failure_preserves_previous_and_heads_up_works(self):
        old = Game(2); before = old.snapshot()
        with self.assertRaises(ValueError): start_postflop(old,attempts=0)
        self.assertEqual(old.snapshot(),before)
        g = start_postflop(old,random.Random(1))
        self.assertEqual(len(g.players),2)
        self.assertEqual(g.practice_mode,"postflop")
        self.assertEqual(old.snapshot(),before)
