import random
import unittest
from unittest.mock import patch
from poker.preflop import choose_preflop, hand_class, OPEN
from poker.engine import Game
from poker.bots import choose_action


def view(hand, position="BB", opener="HJ", size=6, paid=2):
    ranks = "23456789TJQKA"
    hole = [ranks.index(hand[0]), ranks.index(hand[1]) + (0 if hand.endswith("s") else 13)]
    players = [{"stack":200-paid, "street_paid":paid, "folded":False, "position":position},
               {"stack":200-size, "street_paid":size, "folded":False, "position":opener or "BB"}]
    due = size-paid
    return {"hole":hole,"board":[],"style":"慎重","seat":0,"position":position,
            "players":players,"pot":size+paid+1,
            "legal":{"to_call":due,"paid":paid,"required_equity":due/(size+paid+1+due),
                     "can_check":due==0,"can_raise":True,"current_bet":size,
                     "raise_min":size*2-2,"raise_max":200},
            "history":[] if not opener else [{"street":"プリフロップ","action":"レイズ","seat":1,"position":opener}]}


class PreflopTests(unittest.TestCase):
    def test_bb_kjo_defends_hj_three_bb_for_every_personality(self):
        for style in ("慎重","参加多め","積極的"):
            for seed in range(20):
                v = view("KJo"); v["style"] = style
                action, _, decision = choose_preflop(v,random.Random(seed))
                self.assertEqual(action,"call")
                self.assertEqual(decision["features"]["opener_position"],"HJ")
                self.assertIsNone(decision["equity_estimate"])

    def test_trash_folds_but_free_option_checks(self):
        self.assertEqual(choose_preflop(view("Q3o"),random.Random(0))[0],"fold")
        self.assertEqual(choose_preflop(view("Q3o",opener=None,size=2),random.Random(0))[0],"check")
        self.assertEqual(choose_preflop(view("J7o",position="SB",opener="BTN",paid=1),random.Random(0))[0],"fold")

    def test_position_and_size_change_defense(self):
        self.assertEqual(choose_preflop(view("K8o",opener="BTN"),random.Random(0))[0],"call")
        self.assertEqual(choose_preflop(view("K8o",opener="UTG"),random.Random(0))[0],"fold")
        self.assertEqual(choose_preflop(view("KJo",size=30),random.Random(0))[0],"fold")
        self.assertEqual(choose_preflop(view("AA",size=30),random.Random(0))[0],"raise")

    def test_utg_opens_pairs_and_suited_aces(self):
        for hand in ("77","AJs","AKs"):
            action,target,_ = choose_preflop(view(hand,position="UTG",opener=None,size=2,paid=0),random.Random(0))
            self.assertEqual((action,target),("raise",6))
        self.assertNotIn("J7o",OPEN["UTG"])
        self.assertIn("J7o",OPEN["BTN / SB"])

    def test_suits_do_not_change_class(self):
        self.assertEqual(hand_class([11,22]),"KJo")
        self.assertEqual(hand_class([11,9]),"KJs")
        self.assertEqual(hand_class([5,18]),"77")

    def test_real_table_full_preflop_is_legal(self):
        rng = random.Random(731)
        flops = 0
        for _ in range(400):
            g = Game()
            with patch("poker.engine.random.SystemRandom", return_value=rng): g.start_hand()
            for _ in range(80):
                if g.done or g.street > 0: break
                seat = g.actor
                action,target,decision = choose_action(g.public_for_bot(seat),rng)
                g.act(seat,action,target,decision)
            self.assertTrue(g.done or g.street > 0)
            self.assertEqual(sum(p.stack for p in g.players) + (0 if g.done else g.pot),1200)
            flops += g.street > 0
        self.assertGreater(flops,80)

    def test_multiple_callers_tighten_dominated_offsuit_defense(self):
        v = view("KJo")
        v["history"] += [{"street":"プリフロップ","action":"コール","seat":2},
                          {"street":"プリフロップ","action":"コール","seat":3}]
        self.assertEqual(choose_preflop(v,random.Random(0))[0],"fold")

    def test_three_bet_response_distinguishes_own_open_from_cold_call(self):
        v = view("AJs",position="UTG",opener="BTN",size=18,paid=6)
        v["history"].insert(0,{"street":"プリフロップ","action":"レイズ","seat":0,"position":"UTG"})
        self.assertEqual(choose_preflop(v,random.Random(0))[0],"call")
        v["players"].append({"stack":194,"street_paid":6,"folded":False,"position":"HJ"})
        v["history"][0]["seat"] = 2
        self.assertEqual(choose_preflop(v,random.Random(0))[0],"fold")
