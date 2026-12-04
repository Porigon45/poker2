"""Authored, rake-free 100BB training ranges, NOT solver-derived charts.

All inputs are public except the acting player's own two cards. Keep the
ranges explicit so a questionable decision can be inspected and adjusted.
"""
RANKS = "23456789TJQKA"


def expand(text):
    result = set()
    for token in text.split():
        base = token.rstrip("+")
        hi, lo = map(RANKS.index, base[:2])
        suffix = base[2:]
        if token.endswith("+"):
            if hi == lo:
                result.update(RANKS[i] * 2 for i in range(hi, 13))
            else:
                result.update(RANKS[hi] + RANKS[i] + suffix for i in range(lo, hi))
        else:
            result.add(base)
    return frozenset(result)


def hand_class(hole):
    hi, lo = sorted((c % 13 for c in hole), reverse=True)
    return RANKS[hi] + RANKS[lo] + ("" if hi == lo else "s" if hole[0] // 13 == hole[1] // 13 else "o")


OPEN = {k: expand(v) for k, v in {
    "UTG": "55+ A2s+ KTs+ QTs+ JTs T9s 98s 87s ATo+ KJo+ QJo",
    "HJ": "44+ A2s+ K9s+ Q9s+ J9s+ T8s+ 98s 87s 76s ATo+ KTo+ QTo+ JTo",
    "CO": "22+ A2s+ K7s+ Q8s+ J8s+ T8s+ 98s 97s 87s 86s 76s 65s A8o+ KTo+ QTo+ JTo",
    "BTN": "22+ A2s+ K2s+ Q5s+ J7s+ T7s+ 97s+ 87s 86s 76s 75s 65s 54s A2o+ K8o+ Q9o+ J9o+ T9o 98o",
    "SB": "22+ A2s+ K4s+ Q7s+ J7s+ T7s+ 97s+ 87s 86s 76s 75s 65s 54s A2o+ K9o+ Q9o+ J9o+ T9o",
    "BTN / SB": "22+ A2s+ K2s+ Q2s+ J3s+ T5s+ 95s+ 85s+ 75s+ 64s+ 54s 53s 43s A2o+ K2o+ Q7o+ J7o+ T7o+ 97o+ 87o 86o 76o 65o",
}.items()}
BB_EARLY = expand("22+ A2s+ K8s+ Q9s+ J9s+ T8s+ 98s 87s 76s 65s 54s ATo+ KJo+ QJo")
BB_MIDDLE = BB_EARLY | expand("K5s+ Q8s+ J8s+ T7s+ 97s 86s 75s A8o+ KTo+ QTo+ JTo T9o")
BB_LATE = BB_MIDDLE | expand("K2s+ Q5s+ J6s+ T6s+ 96s+ 85s+ 74s+ 64s 53s 43s A2o+ K7o+ Q8o+ J8o+ T8o+ 98o 97o 87o")
COLD_EARLY = expand("55+ ATs+ KQs AQo+")
COLD_LATE = COLD_EARLY | expand("22+ A8s+ KTs+ QTs+ JTs T9s 98s AJo KQo")
PREMIUM = expand("QQ+ AKs AKo")
CONTINUE_3BET = expand("99+ AJs+ KQs AQo+")


def choose_preflop(view, rng):
    legal, pos = view["legal"], view["position"]
    hand = hand_class(view["hole"])
    raises = [h for h in view["history"] if h["street"] == "プリフロップ" and h["action"] == "レイズ"]
    last_raise_index = max((i for i, h in enumerate(view["history"]) if h in raises), default=-1)
    callers = sum(h["action"] == "コール" for h in view["history"][last_raise_index + 1:] if h["street"] == "プリフロップ")
    own_raise = any(h["seat"] == view["seat"] for h in raises)
    opener = (raises[0].get("position") or view["players"][raises[0]["seat"]].get("position", "UTG")) if raises else None
    late_open = opener in ("CO", "BTN", "SB", "BTN / SB")
    opponents = [p for i, p in enumerate(view["players"]) if i != view["seat"] and not p["folded"]]
    own = view["players"][view["seat"]]
    effective = min(own["stack"] + legal["paid"], max((p["stack"] + p["street_paid"] for p in opponents), default=0)) / 2
    price = legal["required_equity"]
    size_bb = legal["current_bet"] / 2
    pair = len(hand) == 2
    speculative = (pair and hand[0] in "2345678") or (hand.endswith("s") and hand[0] in "23456789T")
    action = "fold"
    profile = ""
    if not raises:
        entry = OPEN.get(pos, OPEN["HJ"])
        # Personalities only mix in extra boundary hands; core hands stay playable.
        order = ["UTG", "HJ", "CO", "BTN"]
        wider = OPEN[order[min(order.index(pos) + 1, 3)]] if pos in order else entry
        enter = hand in entry or (view["style"] == "参加多め" and hand in wider and rng.random() < .35)
        action = "raise" if enter else "check" if legal["can_check"] else "fold"
        profile = f"{pos}のオープン範囲" if pos != "BB" else "BBでリンプに対応する範囲（弱い手は無料でチェック）"
    elif len(raises) == 1:
        defend = (BB_LATE if late_open and opener != "CO" else BB_MIDDLE if opener == "CO" else BB_EARLY) if pos == "BB" else COLD_LATE if late_open else COLD_EARLY
        if pos in ("SB", "BTN / SB"):
            defend = defend & expand("66+ ATs+ KJs+ QJs AJo+ KQo")
        # Small opens offer BB a discount. Large opens demand stronger holdings.
        if pos == "BB" and size_bb <= 2.5 and price <= .29:
            defend |= BB_MIDDLE if not late_open else BB_LATE
        if size_bb > 4 or price > .36:
            defend &= expand("77+ ATs+ KQs AJo+ KQo")
        if size_bb > 8 or price > .43:
            defend &= expand("TT+ AQs+ AKo")
        if callers >= 2:
            defend &= expand("22+ A2s+ KTs+ QTs+ JTs T9s 98s AQo+")
        if speculative and (effective < 25 or legal["to_call"] > effective * 2 * .12):
            defend = defend - {hand}
        three_bet = hand in PREMIUM
        mixed = expand("JJ AQs AJs KQs A5s A4s") if not late_open else expand("99 TT JJ ATs+ KQs AQo A5s A4s")
        if hand in mixed and size_bb <= 4:
            three_bet = rng.random() < (.45 if hand in expand("TT+ AQs+ AQo") else .18)
        if late_open and hand in expand("JJ+ AQs+ AKo"):
            three_bet = True
        action = "raise" if three_bet else "call" if hand in defend else "fold"
        profile = f"{opener}の{size_bb:g}BBオープンに対する{pos}の防衛範囲"
    else:
        # Cold calls to a 3-bet are tighter than defending one's own open.
        defend = CONTINUE_3BET if own_raise and len(raises) == 2 else expand("QQ+ AKs AKo")
        if size_bb > 18:
            defend &= expand("JJ+ AQs+ AKo")
        if len(raises) >= 3 or legal["to_call"] > effective * 2 * .4:
            defend &= expand("QQ+ AKs AKo")
        four_bet = hand in expand("KK+ AKs") or hand == "AA"
        action = "raise" if four_bet else "call" if hand in defend else "fold"
        profile = "自分のオープンへの再レイズ対応" if own_raise else "先行レイズが複数ある場面の強い範囲"
    if legal["can_check"] and action in ("fold", "call"):
        action = "check"
    if action == "raise" and not legal["can_raise"]:
        action = "check" if legal["can_check"] else "call"
    target = None
    if action == "raise":
        if not raises:
            target = 6 + 2 * callers
        else:
            oop = pos in ("SB", "BB", "BTN / SB") and opener not in ("SB", "BTN / SB")
            multiplier = (4 if oop else 3) if len(raises) == 1 else (2.5 if oop else 2.2)
            target = round(legal["current_bet"] * (multiplier + callers))
        target = max(legal["raise_min"], min(target, legal["raise_max"]))
    reason = f"{hand}を{profile}と照合しました。追加{legal['to_call']}点、支払い済み{legal['paid']}点、必要勝率{price:.1%}を確認し、サイズと有効スタックに応じて範囲を絞ります。"
    return action, target, {
        "purpose": "プリフロップの参加・防衛", "reason": reason,
        "style": view["style"], "known_hole": view["hole"][:], "known_board": [],
        "position": pos, "opponents": len(opponents), "required_equity": round(price, 4),
        "equity_estimate": None,
        "features": {"hand_class": hand, "opener_position": opener, "raise_count": len(raises),
                     "range_profile": profile, "callers": callers, "effective_stack_bb": effective, "open_size_bb": size_bb},
        "limitation": "手作りのポジション別レンジによる近似です。GTO表ではなく、プリフロップの勝率・EVは計算していません。100BBを基準とし、短いスタックへの対応も簡略化しています。",
    }
