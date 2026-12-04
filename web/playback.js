'use strict';

// Presentation only: never reconstruct betting rules or modify authoritative state.
// Each source snapshot is already filtered by the server for this player.
(function (root) {
  function actionLabel(entry) {
    if (!entry) return '';
    const amount = ['レイズ', 'ベット'].includes(entry.action)
      ? `合計${entry.target}点` : entry.amount ? `${entry.amount}点` : '';
    return `${entry.position || entry.name}：${entry.action}${amount ? ' ' + amount : ''}`;
  }

  function mask(snapshot) {
    const view = structuredClone(snapshot);
    view.done = false;
    view.legal = null;
    view.actor = null;
    view.payouts = [];
    view.hero_net = null;
    view.players.forEach((p, i) => { if (i !== 0) { p.hole = []; p.hand_name = null; } });
    view.history = view.history.map(({decision, ...entry}) => entry);
    return view;
  }

  function buildSteps(previous, snapshots) {
    // A folded player has no decisions left: keep the complete history for
    // review, but do not make them watch the opponents finish the hand.
    const final = snapshots[snapshots.length - 1];
    if (final?.done && final.players[0]?.folded) return [];
    const steps = [];
    for (const snapshot of snapshots) {
      if (!previous || previous.hand_number !== snapshot.hand_number) {
        steps.push({kind:'deal', game:mask(snapshot), fromCard:0, label:snapshot.practice_mode === 'postflop' ? 'フロップから開始' : '手札を配布'});
      } else if (snapshot.history.length > previous.history.length) {
        const entry = snapshot.history[snapshot.history.length - 1];
        const view = mask(snapshot);
        // Settlement and a new street may already be present in the server snapshot.
        // Show the action first, at its original board and before any payout.
        view.board = previous.board.slice();
        view.street = entry.street;
        view.pot = entry.pot_before + entry.amount;
        view.players = previous.players.map((p, i) => ({
          ...structuredClone(p),
          stack:p.stack - (i === entry.seat ? entry.amount : 0),
          total_paid:p.total_paid + (i === entry.seat ? entry.amount : 0),
          street_paid:i === entry.seat ? entry.target : p.street_paid,
          folded:p.folded || (i === entry.seat && entry.action === 'フォールド'),
          last_action:i === entry.seat ? actionLabel(entry).split('：').slice(1).join('：') : p.last_action,
          hole:i === 0 ? p.hole.slice() : [],
          hand_name:null,
        }));
        steps.push({kind:'action', game:view, entry, seat:entry.seat, label:actionLabel(entry)});
        let count = previous.board.length;
        while (count < snapshot.board.length) {
          const fromCard = count;
          count = count === 0 ? 3 : count + 1;
          const dealt = mask(view);
          dealt.board = snapshot.board.slice(0, count);
          dealt.street = {3:'フロップ',4:'ターン',5:'リバー'}[count];
          dealt.players.forEach(p => { p.street_paid = 0; if (!p.folded && p.stack) p.last_action = ''; });
          steps.push({kind:'board', game:dealt, fromCard, label:dealt.street});
        }
      }
      previous = snapshot;
    }
    return steps;
  }

  const api = {buildSteps, actionLabel};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.PokerPlayback = api;
})(globalThis);
