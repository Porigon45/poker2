"""Generate natural preflop participation, never select by the flop texture."""
import random
from .engine import Game
from .bots import choose_action


def fresh_game(previous):
    game = Game(len(previous.players))
    game.dealer, game.hand_number = previous.dealer, previous.hand_number
    return game


def start_postflop(previous, rng=None, attempts=240):
    rng = rng or random.Random()
    for _ in range(attempts):
        game = fresh_game(previous)
        game.start_hand()
        for _ in range(80):
            if game.done or game.street != 0:
                break
            seat = game.actor
            action, target, decision = choose_action(game.public_for_bot(seat), rng)
            game.act(seat, action, target, decision)
            game.history[-1]["automatic"] = True
        live = [p for p in game.players if not p.folded]
        # Conditions concern participation and betting only; do not inspect cards.
        if (not game.done and game.street == 1 and not game.players[0].folded
                and 2 <= len(live) <= 3 and all(p.stack > 0 for p in live) and game.pot <= 120):
            game.practice_mode = "postflop"
            game.practice_info = "全員100BBからプリフロップを自動進行。あなたが参加した2〜3人のフロップです。ボードの当たり外れでは選別していません。"
            return game
    raise ValueError("練習局面を作れませんでした。もう一度「次のハンド」を押してください。")
