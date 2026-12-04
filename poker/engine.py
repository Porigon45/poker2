"""No-limit hold'em state machine; no networking and no strategy code."""
from dataclasses import dataclass, field
import random
from .cards import evaluate, hand_name, card_text

STREETS = ["プリフロップ", "フロップ", "ターン", "リバー"]
BOT_NAMES = ["Sora", "Mugi", "Ren", "Nagi", "Haru"]
STYLES = ["慎重", "参加多め", "積極的", "慎重", "参加多め"]


@dataclass
class Player:
    name: str
    style: str
    stack: int = 200
    hole: list = field(default_factory=list)
    folded: bool = False
    street_paid: int = 0
    total_paid: int = 0
    acted_at: int | None = None
    last_action: str = ""


class Game:
    def __init__(self, seats=6):
        if seats not in (2, 6):
            raise ValueError("人数は2人または6人です")
        self.players = [Player("あなた", "プレイヤー")]
        self.players += [Player(BOT_NAMES[i], STYLES[i]) for i in range(seats - 1)]
        self.dealer = seats - 1
        self.hand_number = 0
        self.done = True
        self.history = []
        self.board = []
        self.payouts = []
        self.actor = None
        self.bankroll_in = 200 * seats
        self.hero_start = 200
        self.hero_net = 0
        self.rebuys = []
        self.street = 0
        self.current_bet = 0
        self.last_full_raise = 2
        self.pending = set()
        self.practice_mode = "normal"
        self.practice_info = None

    @property
    def pot(self):
        return sum(p.total_paid for p in self.players)

    def start_hand(self):
        if not self.done:
            raise ValueError("現在のハンドを終了してから次へ進んでください")
        self.hand_number += 1
        self.dealer = (self.dealer + 1) % len(self.players)
        self.board, self.history, self.payouts, self.rebuys = [], [], [], []
        self.street, self.current_bet, self.last_full_raise = 0, 2, 2
        self.done = False
        self.deck = list(range(52))
        random.SystemRandom().shuffle(self.deck)
        for p in self.players:
            if p.stack < 2:
                added = 200 - p.stack
                p.stack += added
                self.bankroll_in += added
                self.rebuys.append({"name": p.name, "amount": added})
            p.hole, p.folded, p.street_paid, p.total_paid = [], False, 0, 0
            p.acted_at, p.last_action = None, ""
        self.hero_start = self.players[0].stack
        for _ in range(2):
            for offset in range(1, len(self.players) + 1):
                self.players[(self.dealer + offset) % len(self.players)].hole.append(self.deck.pop())
        self.sb = self.dealer if len(self.players) == 2 else (self.dealer + 1) % len(self.players)
        self.bb = (self.sb + 1) % len(self.players)
        for idx, amount, label in [(self.sb, 1, "SB"), (self.bb, 2, "BB")]:
            self._pay(idx, amount)
            self.players[idx].last_action = label
            self.history.append({"street": STREETS[0], "seat": idx, "name": self.players[idx].name, "position": self.position(idx),
                                 "action": label, "amount": amount, "pot_before": self.pot - amount})
        self.pending = {i for i, p in enumerate(self.players) if p.stack > 0}
        self._advance(self.bb)

    def _pay(self, idx, amount):
        p = self.players[idx]
        amount = min(amount, p.stack)
        p.stack -= amount
        p.street_paid += amount
        p.total_paid += amount

    def _can_raise(self, idx):
        p = self.players[idx]
        other_can_call = any(i != idx and not q.folded and q.stack > 0
                             for i, q in enumerate(self.players))
        reopened = (p.acted_at is None or self.current_bet - p.acted_at >= self.last_full_raise
                    or (p.acted_at == 0 and self.current_bet > 0))
        return other_can_call and reopened and p.street_paid + p.stack > self.current_bet

    def legal(self, idx=None):
        if self.done or self.actor is None:
            return None
        idx = self.actor if idx is None else idx
        if idx != self.actor:
            return None
        p = self.players[idx]
        due = max(0, self.current_bet - p.street_paid)
        maximum = p.street_paid + p.stack
        minimum = self.current_bet + self.last_full_raise if self.current_bet else 2
        call = min(due, p.stack)
        cap = p.total_paid + call
        eligible_after_call = sum(min(q.total_paid + (call if i == idx else 0), cap)
                                  for i, q in enumerate(self.players))
        return {"to_call": min(due, p.stack), "full_to_call": due,
                "can_check": due == 0, "can_raise": self._can_raise(idx),
                "raise_min": min(minimum, maximum), "full_raise_min": minimum,
                "raise_max": maximum, "current_bet": self.current_bet,
                "paid": p.street_paid, "eligible_pot_after_call": eligible_after_call,
                "required_equity": call / eligible_after_call if call and eligible_after_call else 0}

    def act(self, idx, action, target=None, decision=None):
        if self.done or idx != self.actor:
            raise ValueError("そのプレイヤーの手番ではありません")
        p, legal = self.players[idx], self.legal(idx)
        before, paid, old_bet = self.pot, 0, self.current_bet
        if action == "fold":
            p.folded = True
            label = "フォールド"
        elif action == "check":
            if not legal["can_check"]:
                raise ValueError("ベットに直面しているためチェックできません")
            label = "チェック"
        elif action == "call":
            if legal["can_check"]:
                raise ValueError("コール額がありません。チェックを選んでください")
            paid = legal["to_call"]
            self._pay(idx, paid)
            label = "コール"
        elif action == "raise":
            if not legal["can_raise"]:
                raise ValueError("現在レイズできません")
            if type(target) is not int or not legal["raise_min"] <= target <= legal["raise_max"]:
                raise ValueError("レイズ額が許容範囲外です")
            if target < legal["full_raise_min"] and target != legal["raise_max"]:
                raise ValueError("最小額未満のレイズはオールインのみです")
            paid = target - p.street_paid
            self._pay(idx, paid)
            self.current_bet = target
            increase = target - old_bet
            if increase >= self.last_full_raise:
                self.last_full_raise = increase
            label = "ベット" if old_bet == 0 else "レイズ"
            self.pending.update(i for i, q in enumerate(self.players)
                                if i != idx and not q.folded and q.stack > 0
                                and q.street_paid < self.current_bet)
        else:
            raise ValueError("不明なアクションです")
        self.pending.discard(idx)
        p.acted_at = self.current_bet
        p.last_action = label + (f" {p.street_paid}" if action == "raise" else f" {paid}" if paid else "")
        if p.stack == 0 and not p.folded:
            p.last_action += "（オールイン）"
        entry = {"street": STREETS[self.street], "seat": idx, "name": p.name, "position": self.position(idx),
                 "action": label, "amount": paid, "target": p.street_paid,
                 "pot_before": before, "board": self.board[:],
                 "to_call": legal["to_call"],
                 "required_equity": legal["required_equity"],
                 "eligible_pot_after_call": legal["eligible_pot_after_call"]}
        if decision:
            entry["decision"] = decision
        self.history.append(entry)
        self._advance(idx)

    def _deal_street(self):
        self.street += 1
        self.deck.pop()  # burn
        self.board.extend(self.deck.pop() for _ in range(3 if self.street == 1 else 1))
        self.current_bet, self.last_full_raise = 0, 2
        for p in self.players:
            p.street_paid, p.acted_at = 0, None
            if not p.folded and p.stack:
                p.last_action = ""
        self.pending = {i for i, p in enumerate(self.players) if not p.folded and p.stack > 0}

    def _advance(self, after):
        live = [i for i, p in enumerate(self.players) if not p.folded]
        if len(live) == 1:
            return self._settle()
        self.pending = {i for i in self.pending if not self.players[i].folded and self.players[i].stack > 0}
        able = [i for i in live if self.players[i].stack > 0]
        if len(able) <= 1:
            # A lone player may call/fold an outstanding wager, but cannot bet into an empty side pot.
            self.pending = {i for i in self.pending if self.players[i].street_paid < self.current_bet}
        if self.pending:
            for step in range(1, len(self.players) + 1):
                idx = (after + step) % len(self.players)
                if idx in self.pending:
                    self.actor = idx
                    return
        if self.street == 3:
            return self._settle()
        self._deal_street()
        self._advance(self.dealer)

    def _settle(self):
        live = [i for i, p in enumerate(self.players) if not p.folded]
        self.payouts = []
        levels = sorted({p.total_paid for p in self.players if p.total_paid > 0})
        previous = 0
        scores = {i: evaluate(self.players[i].hole + self.board) for i in live} if len(live) > 1 else {}
        pots = []
        for level in levels:
            contributors = [i for i, p in enumerate(self.players) if p.total_paid >= level]
            amount = (level - previous) * len(contributors)
            previous = level
            eligible = [i for i in live if self.players[i].total_paid >= level]
            refund = len(contributors) == 1
            recipients = contributors if refund else eligible
            if not recipients:
                raise RuntimeError("ポットの受取資格者がいません")
            # Folded contributions do not create a new side pot by themselves.
            # Merge before splitting so an odd chip is awarded once per actual pot.
            if pots and not refund and not pots[-1]["refund"] and pots[-1]["eligible"] == eligible:
                pots[-1]["amount"] += amount
            else:
                pots.append({"amount": amount, "eligible": recipients, "refund": refund})
        for pot in pots:
            amount, eligible = pot["amount"], pot["eligible"]
            if pot["refund"]:
                winners = eligible[:]
                kind = "未コール分の返却"
            else:
                best = max((scores[i] for i in eligible), default=None) if scores else None
                winners = [i for i in eligible if not scores or scores[i] == best]
                kind = "メインポット" if not self.payouts else "サイドポット"
            # Odd chips go to the first tied winner clockwise from the button.
            winners.sort(key=lambda i: (i - self.dealer - 1) % len(self.players))
            share, odd = divmod(amount, len(winners))
            awards = []
            for j, idx in enumerate(winners):
                won = share + int(j < odd)
                self.players[idx].stack += won
                awards.append({"seat": idx, "name": self.players[idx].name, "amount": won})
            self.payouts.append({"kind": kind, "amount": amount, "awards": awards})
        self.done, self.actor = True, None
        self.hero_net = self.players[0].stack - self.hero_start
        if sum(p.stack for p in self.players) != self.bankroll_in:
            raise RuntimeError("チップの合計が一致しません")

    def position(self, idx):
        if len(self.players) == 2:
            return "BTN / SB" if idx == self.dealer else "BB"
        return ["BTN", "SB", "BB", "UTG", "HJ", "CO"][(idx - self.dealer) % 6]

    def snapshot(self):
        return {"practice_mode": self.practice_mode, "practice_info": self.practice_info,
                "hand_number": self.hand_number, "revision": len(self.history), "street": STREETS[self.street], "done": self.done,
                "board": self.board[:], "pot": self.pot, "actor": self.actor,
                "dealer": self.dealer, "legal": self.legal() if self.actor == 0 else None,
                "hero_net": self.hero_net if self.done else None, "rebuys": self.rebuys,
                "players": [{"name": p.name, "style": p.style, "stack": p.stack,
                             "position": self.position(i), "folded": p.folded,
                             "street_paid": p.street_paid, "total_paid": p.total_paid,
                             "last_action": p.last_action,
                             "hole": p.hole[:] if i == 0 or self.done else [],
                             "hand_name": hand_name(p.hole + self.board) if self.done and len(self.board) >= 3 else None}
                            for i, p in enumerate(self.players)],
                "history": [{k: v for k, v in h.items() if k != "decision" or self.done} for h in self.history],
                "payouts": self.payouts if self.done else []}

    def public_for_bot(self, idx):
        """Only information this player can know. In particular: no deck or other hole cards."""
        return {"hole": self.players[idx].hole[:], "board": self.board[:],
                "seat": idx, "position": self.position(idx), "style": self.players[idx].style,
                "street": self.street, "pot": self.pot, "legal": self.legal(idx),
                "players": [{"stack": p.stack, "folded": p.folded,
                             "street_paid": p.street_paid, "position": self.position(i)} for i, p in enumerate(self.players)],
                "history": [{k: v for k, v in h.items() if k != "decision"} for h in self.history]}
