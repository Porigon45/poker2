import random
import unittest
from poker.engine import Game
from poker.bots import choose_action, run_until_human
from tests.test_cards import cards


class EngineTests(unittest.TestCase):
    def test_blinds_and_heads_up_order(self):
        game = Game(2); game.start_hand()
        self.assertEqual(game.dealer, 0)
        self.assertEqual(game.sb, 0)
        self.assertEqual(game.actor, 0)
        game.act(0, "call"); self.assertEqual(game.actor, 1)
        game.act(1, "check")
        self.assertEqual(game.street, 1); self.assertEqual(game.actor, 1)

    def test_big_blind_gets_option_after_limp(self):
        game = Game(); game.start_hand()
        for _ in range(5): game.act(game.actor, "call")
        self.assertEqual(game.actor, game.bb)
        self.assertTrue(game.legal()["can_check"])
        self.assertTrue(game.legal()["can_raise"])

    def test_invalid_action_is_nonmutating(self):
        game = Game(); game.start_hand()
        before = game.snapshot()
        for action, target in [("check", None), ("raise", 3), ("raise", 300), ("raise", 4.0), ("x", None)]:
            with self.assertRaises(ValueError): game.act(game.actor, action, target)
            self.assertEqual(before, game.snapshot())

    def test_fold_and_uncalled_return(self):
        game = Game(2); game.start_hand()
        game.act(0, "raise", 100); game.act(1, "fold")
        self.assertTrue(game.done)
        self.assertEqual(game.players[0].stack, 202)
        self.assertEqual(game.players[1].stack, 198)
        self.assertEqual(sum(x["amount"] for x in game.payouts), 102)
        self.assertEqual(game.payouts[-1]["kind"], "未コール分の返却")

    def test_short_allin_does_not_reopen_but_cumulative_does(self):
        game = Game(); game.start_hand()
        game.act(3, "raise", 10)
        game.players[4].stack = 14
        game.bankroll_in = sum(p.stack + p.total_paid for p in game.players)
        game.act(4, "raise", 14)
        game.act(5, "call"); game.act(0, "fold"); game.act(1, "fold"); game.act(2, "fold")
        self.assertEqual(game.actor, 3)
        self.assertFalse(game.legal()["can_raise"])
        # Directly verify cumulative reopening at the original raiser's turn.
        game.current_bet = 18
        self.assertTrue(game.legal()["can_raise"])

    def test_check_then_short_allin_may_raise(self):
        game = Game(2); game.start_hand(); game.act(0,"call"); game.act(1,"check")
        game.act(1,"check")
        game.players[0].stack = 1
        game.bankroll_in = sum(p.stack + p.total_paid for p in game.players)
        game.act(0,"raise",1)
        # No other player has chips, so the only remaining player cannot raise into an empty side pot.
        self.assertFalse(game.legal()["can_raise"])

    def test_checked_player_may_raise_short_opening_bet_with_another_live_stack(self):
        game = Game(); game.start_hand()
        for _ in range(5): game.act(game.actor,"call")
        game.act(game.actor,"check")
        self.assertEqual(game.actor,1)
        game.act(1,"check")
        game.players[2].stack = 1
        game.bankroll_in = sum(p.stack + p.total_paid for p in game.players)
        game.act(2,"raise",1); game.act(3,"call")
        game.act(4,"fold"); game.act(5,"fold"); game.act(0,"fold")
        self.assertEqual(game.actor,1)
        self.assertTrue(game.legal()["can_raise"])

    def test_short_stack_call_runs_out_and_returns_excess(self):
        game = Game(2); game.players[0].stack = 25; game.bankroll_in = 225
        game.start_hand(); game.act(0,"raise",25); game.act(1,"call")
        self.assertTrue(game.done); self.assertEqual(len(game.board),5)
        self.assertEqual(sum(p.stack for p in game.players),225)

    def test_pot_odds_exclude_uncallable_excess(self):
        game = Game(2); game.players[1].stack = 25; game.bankroll_in = 225
        game.start_hand(); game.act(0,"raise",200)
        legal = game.legal()
        self.assertEqual(legal["to_call"],23)
        self.assertEqual(legal["eligible_pot_after_call"],50)
        self.assertAlmostEqual(legal["required_equity"],23/50)

    def test_sidepots_and_folded_money(self):
        game = Game(); game.done = False
        holes = ["Ac Ad", "Kc Kd", "Qc Qd", "Jc Jd", "Tc Td", "8c 8d"]
        game.board = cards("2c 3d 5h 7s 9c")
        contributions = [30,60,100,100,0,0]
        for i,p in enumerate(game.players):
            p.hole = cards(holes[i]); p.total_paid = contributions[i]; p.stack = 200 - contributions[i]; p.folded = i >= 3
        game._settle()
        self.assertEqual([p.stack for p in game.players], [290,230,180,100,200,200])
        self.assertEqual([p["amount"] for p in game.payouts], [120,90,80])

    def test_split_and_odd_chip(self):
        game = Game(); game.done = False; game.dealer = 0
        game.board = cards("Ac Kc Qc Jc Tc")
        holes = ["2d 3d", "4d 5d", "6d 7d", "8d 9d", "Td Jd", "Qd Kd"]
        for i,p in enumerate(game.players):
            p.hole = cards(holes[i]); p.total_paid = 1 if i < 3 else 0
            p.stack = 200 - p.total_paid; p.folded = i >= 2
        game._settle()
        self.assertEqual(game.players[0].stack,200)
        self.assertEqual(game.players[1].stack,201)

    def test_folded_blinds_do_not_create_extra_sidepots(self):
        game = Game(); game.done = False; game.dealer = 0
        game.board = cards("Ac Kc Qc Jc Tc")
        holes = ["2d 3d", "4d 5d", "6d 7d", "8d 9d", "Td Jd", "Qd Kd"]
        # Three contribution levels, but only one group of eligible players.
        for i,p in enumerate(game.players):
            p.hole = cards(holes[i]); p.total_paid = [15,1,2,0,0,15][i]
            p.stack = 200 - p.total_paid; p.folded = i not in (0,5)
        game._settle()
        self.assertEqual(len(game.payouts),1)
        self.assertEqual(game.payouts[0]["amount"],33)
        self.assertEqual(game.players[0].stack,201)
        self.assertEqual(game.players[5].stack,202)

    def test_no_hidden_information_in_snapshot_or_bot_input(self):
        game = Game(); game.start_hand()
        action,target,decision = choose_action(game.public_for_bot(game.actor), random.Random(1))
        game.act(game.actor,action,target,decision)
        public = game.snapshot()
        self.assertFalse(public["done"])
        self.assertTrue(all(not p["hole"] for p in public["players"][1:]))
        self.assertTrue(all("decision" not in h for h in public["history"]))
        view = game.public_for_bot(game.actor)
        self.assertNotIn("deck",view)
        self.assertTrue(all("hole" not in p for p in view["players"]))
        first = choose_action(view,random.Random(42))
        for i,p in enumerate(game.players):
            if i != game.actor: p.hole = [50,51]
        game.deck.reverse()
        self.assertEqual(first,choose_action(game.public_for_bot(game.actor),random.Random(42)))

    def test_2000_random_hands_conserve_chips_and_terminate(self):
        rng = random.Random(2204)
        for seats in (2,6):
            game = Game(seats)
            for _ in range(1000):
                game.start_hand()
                for step in range(200):
                    if game.done: break
                    idx = game.actor; legal = game.legal()
                    actions = ["check" if legal["can_check"] else "call", "fold"]
                    if legal["can_raise"]: actions.append("raise")
                    action = rng.choice(actions)
                    target = rng.choice([legal["raise_min"],legal["raise_max"]]) if action == "raise" else None
                    game.act(idx,action,target)
                    self.assertTrue(all(p.stack >= 0 for p in game.players))
                    if not game.done: self.assertEqual(sum(p.stack + p.total_paid for p in game.players),game.bankroll_in)
                self.assertTrue(game.done)
                self.assertEqual(sum(p.stack for p in game.players),game.bankroll_in)
                all_cards = game.board + [c for p in game.players for c in p.hole] + game.deck
                self.assertEqual(len(all_cards),len(set(all_cards)))

    def test_100_bot_hands_are_legal_and_reviewable(self):
        rng = random.Random(882)
        game = Game()
        for _ in range(100):
            game.start_hand()
            for _ in range(200):
                if game.done: break
                idx = game.actor
                action,target,decision = choose_action(game.public_for_bot(idx),rng)
                game.act(idx,action,target,decision)
            self.assertTrue(game.done)
            self.assertTrue(any("decision" in h for h in game.snapshot()["history"]))
            self.assertEqual(sum(p.stack for p in game.players),game.bankroll_in)
