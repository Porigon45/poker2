"""Transparent, intentionally approximate opponents. This is not a GTO solver."""
import random
from .cards import evaluate, card_text
from .preflop import choose_preflop


def estimate_equity(hole, board, opponents, rng, samples=48):
    """Monte Carlo against uniform unseen hands, NOT inferred opponent ranges."""
    known = set(hole + board)
    unseen = [c for c in range(52) if c not in known]
    points = 0.0
    for _ in range(samples):
        drawn = rng.sample(unseen, 5 - len(board) + opponents * 2)
        runout = board + drawn[:5 - len(board)]
        own = evaluate(hole + runout)
        offset = 5 - len(board)
        others = [evaluate(drawn[offset + i * 2:offset + i * 2 + 2] + runout) for i in range(opponents)]
        best = max([own] + others)
        if own == best:
            points += 1 / (1 + sum(s == own for s in others))
    return points / samples


def draw_features(hole, board):
    cards = hole + board
    flush_draw = len(board) < 5 and any(sum(c // 13 == s for c in cards) == 4 for s in range(4))
    ranks = {c % 13 + 2 for c in cards}
    if 14 in ranks:
        ranks.add(1)
    straight_draw = len(board) < 5 and any(sum(r in ranks for r in range(lo, lo + 5)) == 4 for lo in range(1, 11))
    return bool(flush_draw), bool(straight_draw)


def choose_action(view, rng=None):
    rng = rng or random.Random()
    legal = view["legal"]
    hole, board, style = view["hole"], view["board"], view["style"]
    opponents = sum(not p["folded"] for i, p in enumerate(view["players"]) if i != view["seat"])
    due, pot = legal["to_call"], view["pot"]
    required = legal["required_equity"]
    passive = "check" if legal["can_check"] else "call"
    if not board:
        return choose_preflop(view, rng)
    else:
        equity = estimate_equity(hole, board, opponents, rng)
        flush_draw, straight_draw = draw_features(hole, board)
        draw = flush_draw or straight_draw
        strength = evaluate(hole + board)[0]
        tolerance = .035 if style == "慎重" else -.055 if style == "参加多め" else -.005
        attractive = equity > max(.40, 1 / (opponents + 1) + .16)
        value = attractive and (strength >= 1 or equity > .73)
        bluff_rate = .28 if style == "積極的" else .08 if style == "慎重" else .13
        bluff = opponents <= 2 and not value and rng.random() < bluff_rate * (1 if draw or len(board) == 5 else .35)
        if not legal["can_check"] and equity < required + tolerance:
            action = "raise" if bluff and draw and legal["can_raise"] and due <= pot * .4 else "fold"
        elif legal["can_raise"] and ((value and rng.random() < .76) or (bluff and legal["can_check"])):
            action = "raise"
        else:
            action = passive
        if action == "raise":
            purpose = "バリュー狙い（近似）" if value else "セミブラフ" if draw else "ブラフ"
            reason = ("弱い手からのコールを狙い、確率的にベットを選びました。相手の実際のコール範囲は推定できていません。"
                      if value else "相手が降りる可能性を狙い、確率的にベットを選びました。"
                      + ("役の完成による改善も見込んでいます。" if draw else "コールされた場合の勝ち目は限定的です。"))
        elif action == "fold":
            purpose = "損失を抑える"
            reason = "必要勝率と参考の概算勝率、対戦相手の人数、性格による余裕幅を比較し、今回は降りました。"
        else:
            purpose = "ポットを抑える／次のカードを見る"
            reason = "追加の大きな投資を避けて続行しました。チェック可能なら無料で進み、コール時は必要勝率を参考にしています。"
        features = {"flush_draw": flush_draw, "straight_draw": straight_draw}
    target = None
    if action == "raise":
        fraction = rng.choice([.4, .6, .8])
        target = legal["current_bet"] + round((pot + due) * fraction)
        target = max(legal["raise_min"], min(target, legal["raise_max"]))
    decision = {"purpose": purpose, "reason": reason, "style": style,
                "known_hole": hole[:], "known_board": board[:],
                "position": view["position"], "opponents": opponents,
                "required_equity": round(required, 4),
                "equity_estimate": round(equity, 3) if equity is not None else None,
                "features": features,
                "limitation": "ルールベースの近似判断です。勝率は一様ランダムな相手手札への48回試行で、レンジ推定・GTO・厳密なEVではありません。"}
    return action, target, decision


def run_until_human(game, on_step=None):
    rng = random.Random()
    for _ in range(250):
        if game.done or game.actor == 0:
            return
        idx = game.actor
        action, target, decision = choose_action(game.public_for_bot(idx), rng)
        game.act(idx, action, target, decision)
        if on_step:
            on_step(game.snapshot())
    raise RuntimeError("自動進行の安全上限に達しました")
