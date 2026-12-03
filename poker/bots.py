"""Transparent, intentionally approximate opponents. This is not a GTO solver."""
import random
from .cards import evaluate, card_text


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


def preflop_strength(hole):
    high, low = sorted((c % 13 + 2 for c in hole), reverse=True)
    if high == low:
        return min(.99, .45 + high / 25)
    suited = hole[0] // 13 == hole[1] // 13
    gap = high - low
    return min(.95, high / 14 * .45 + low / 14 * .2 + .06 * suited
               + (.04 if gap == 1 else .02 if gap == 2 else 0) + (.08 if high == 14 else 0))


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
    raises = sum(h.get("action") in ("レイズ", "ベット") for h in view["history"] if h["street"] == "プリフロップ")
    threshold = .0
    if not board:
        strength = preflop_strength(hole)
        late = view["position"] in ("BTN", "BTN / SB", "CO")
        threshold = (.49 if late else .61) if not raises else .67 + min(raises - 1, 2) * .06
        threshold += .045 if style == "慎重" else -.075 if style == "参加多め" else -.015
        if due > 12:
            threshold += .065
        if legal["can_check"]:
            action = "raise" if strength > .78 and legal["can_raise"] else "check"
        elif strength < threshold:
            action = "fold"
        elif legal["can_raise"] and (not raises or strength > .85 or (strength > .63 and rng.random() < .07)):
            action = "raise"
        else:
            action = "call"
        purpose = "バリュー／参加する範囲の調整" if action == "raise" else "参加ハンドの選別"
        reason = (f"{view['position']}からの参加。手札の高さ・ペア・同じマーク・つながりを簡易スコアで評価し、"
                  f"先行レイズ{raises}回と相手に払う額に応じて参加基準を調整しました。")
        equity = None
        features = {"hand_score": round(strength, 2), "entry_threshold": round(threshold, 2)}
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
        if not board:
            target = 6 if legal["current_bet"] <= 2 else legal["current_bet"] * 3
        else:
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


def run_until_human(game):
    rng = random.Random()
    for _ in range(250):
        if game.done or game.actor == 0:
            return
        idx = game.actor
        action, target, decision = choose_action(game.public_for_bot(idx), rng)
        game.act(idx, action, target, decision)
    raise RuntimeError("自動進行の安全上限に達しました")
