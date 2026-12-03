'use strict';
const $ = id => document.getElementById(id);
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const SUITS = ['♣', '♦', '♥', '♠'], RANKS = '23456789TJQKA';
const pct = n => `${(n * 100).toFixed(1)}%`;
const signed = n => `${n > 0 ? '+' : ''}${n}`;
// Keep manual QA records separate from the player's first-run data.
const STORE = new URLSearchParams(location.search).get('qa') === '1' ? 'poker-room-qa-v1' : 'poker-room-local-v1';
function loadLocal() {
  try { const x = JSON.parse(localStorage.getItem(STORE)); if (x && Array.isArray(x.saved) && x.stats && Array.isArray(x.seen)) return x; } catch {}
  return {saved: [], stats: {hands: 0, net: 0}, seen: [], run: crypto.randomUUID()};
}
let local = loadLocal(), game = null, busy = false, selected = -1, hints = false, savedId = null, drill;
function persist() {
  try { localStorage.setItem(STORE, JSON.stringify(local)); }
  catch { showError('ブラウザーに保存できません。保存ハンドをJSONで書き出すか、ブラウザーの保存設定を確認してください。'); }
}
function showError(message) { $('error').textContent = message; $('error').hidden = false; }
function cardText(c) { return RANKS[c % 13] + SUITS[Math.floor(c / 13)]; }
function card(c, back = false) {
  if (back) return '<span class="card back" aria-label="裏向きのカード">♠</span>';
  if (c === undefined) return '<span class="card empty" aria-label="未配札">·</span>';
  const suit = Math.floor(c / 13);
  return `<span class="card ${suit === 1 || suit === 2 ? 'red' : ''}" aria-label="${cardText(c)}">${RANKS[c % 13]}<small>${SUITS[suit]}</small></span>`;
}
function updateStats() {
  $('stats').innerHTML = `<div class="stat"><span>終了ハンド</span><strong>${Number(local.stats.hands) || 0}</strong></div><div class="stat"><span>累計の増減</span><strong class="${local.stats.net >= 0 ? 'positive' : 'negative'}">${signed(Number(local.stats.net) || 0)} <small>点</small></strong></div>`;
  $('saved-count').textContent = local.saved.length;
}
async function api(path, data) {
  if (busy) return;
  busy = true; $('busy').hidden = false; $('error').hidden = true;
  document.querySelectorAll('#action-panel button, #start, #new-open').forEach(b => b.disabled = true);
  try {
    const response = await fetch(path, data === undefined ? {} : {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || '操作に失敗しました');
    if (path === '/api/new') { local.run = crypto.randomUUID(); persist(); }
    game = result.game; selected = -1;
    if (game?.done) {
      const key = `${local.run}:${game.hand_number}`;
      if (!local.seen.includes(key)) {
        local.seen.push(key); local.seen = local.seen.slice(-500);
        local.stats.hands += 1; local.stats.net += game.hero_net; persist();
      }
    }
  } catch (err) { showError(err.message || 'サーバーに接続できません。起動しているか確認してください。'); }
  finally { busy = false; $('busy').hidden = true; $('start').disabled = false; $('new-open').disabled = false; render(); }
}
function render() {
  updateStats();
  $('table-wrap').classList.toggle('two-player', game?.players.length === 2);
  if (!game) {
    $('hand-label').textContent = 'NO LIMIT HOLD’EM'; $('street-label').textContent = 'SB 1 · BB 2';
    $('seats').innerHTML = '';
    $('center').innerHTML = '<div class="welcome"><h2>ここは、練習するための卓。</h2><p>相手の動きを見て、選んで、振り返る。<br>何ハンドでも、追加料金なし。</p><button class="primary" id="welcome-start">6人卓で始める</button></div>';
    $('welcome-start').onclick = () => api('/api/new', {seats:6});
    $('action-panel').innerHTML = '<div class="action-title"><strong>100BBからスタート</strong><span>すべて仮想チップです</span></div><p class="result-subtitle">まずは普段どおりにプレイ。ハンドが終わったら、相手の行動にどんな狙いがあったか読んでみましょう。</p><p class="action-helper">2人卓は「卓を設定」から選べます。外部APIへの接続や支払いはありません。</p>';
  } else {
    $('hand-label').textContent = `HAND ${String(game.hand_number).padStart(3, '0')}`;
    $('street-label').textContent = game.done ? 'ハンド終了' : game.street;
    $('seats').innerHTML = game.players.map((p, i) => `<div class="seat seat-${i} ${p.folded ? 'folded' : ''} ${game.actor === i ? 'active' : ''}"><div class="hole">${p.hole.length ? p.hole.map(c => card(c)).join('') : card(undefined, true).repeat(2)}</div><div class="seat-info"><div class="seat-name">${esc(p.name)} <span class="position">${esc(p.position)}</span></div><div class="stack">${p.stack.toLocaleString()}<small>${(p.stack / 2).toFixed(p.stack % 2 ? 1 : 0)}BB</small></div><div class="seat-style">${esc(p.style)}</div></div><div class="seat-action">${esc(p.last_action || '　')}</div></div>`).join('');
    const shownPot = game.done ? game.payouts.filter(p => p.kind !== '未コール分の返却').reduce((sum,p) => sum + p.amount, 0) : game.pot;
    $('center').innerHTML = `<div class="pot-label">${game.done ? '確定ポット' : 'POT'}</div><div class="pot-value">${shownPot.toLocaleString()} <small>点 · ${shownPot / 2}BB</small></div><div class="board">${Array.from({length:5}, (_, i) => card(game.board[i])).join('')}</div>`;
    renderActions();
  }
  renderHistory(); renderHints();
}
function renderActions() {
  if (game.done) {
    const realPots = game.payouts.filter(p => p.kind !== '未コール分の返却');
    const description = realPots.map(p => `${p.kind}：${p.awards.map(a => `${a.name} ${a.amount}点${game.players[a.seat].hand_name ? '（' + game.players[a.seat].hand_name + '）' : ''}`).join(' / ')}`).join('。');
    const folded = game.players[0].folded;
    const title = folded ? 'フォールド。相手の続きも確認できます。' : game.hero_net > 0 ? 'このハンドはプラス。' : game.hero_net === 0 ? 'このハンドは収支ゼロ。' : '次の判断につなげよう。';
    const saved = local.saved.some(s => s.id === `${local.run}:${game.hand_number}`);
    $('action-panel').innerHTML = `<p class="result-title">${title} <span class="${game.hero_net >= 0 ? 'positive' : 'negative'}">${signed(game.hero_net)}点</span></p><p class="result-subtitle">${esc(description)}${game.rebuys.length ? '<br>開始時の補充：' + game.rebuys.map(r => `${esc(r.name)} ${r.amount}点`).join('、') : ''}</p><div class="result-actions"><button class="primary" id="next-hand">次のハンド</button><button class="secondary" id="save-hand" ${saved ? 'disabled' : ''}>${saved ? '保存済み' : 'このハンドを保存'}</button></div><p class="action-helper">勝敗だけで判断せず、履歴から当時の狙いを確認しましょう。次のハンドへ進む前に保存できます。</p>`;
    $('next-hand').onclick = () => api('/api/next', {hand_number:game.hand_number, revision:game.revision});
    $('save-hand').onclick = saveHand;
    return;
  }
  const l = game.legal;
  if (!l) { $('action-panel').textContent = '進行中です…'; return; }
  const callLabel = l.can_check ? 'チェック' : `コール ${l.to_call}点`;
  const betLabel = l.current_bet ? 'レイズ' : 'ベット';
  $('action-panel').innerHTML = `<div class="action-title"><strong>どうプレイしますか？</strong><span>${game.players[0].position} · ${game.players[0].stack / 2}BB</span></div><div class="actions"><button class="fold-button" id="fold">フォールド</button><button class="secondary" id="call">${callLabel}</button><button class="primary" id="raise" ${!l.can_raise ? 'disabled' : ''}>${betLabel} ${l.raise_min}点</button></div>${l.can_raise ? `<div class="raise-controls"><label for="raise-range">合計額</label><input id="raise-range" type="range" min="${l.raise_min}" max="${l.raise_max}" value="${l.raise_min}" step="1" aria-label="ベット・レイズ後の合計額"><input id="raise-input" type="number" min="${l.raise_min}" max="${l.raise_max}" step="1" value="${l.raise_min}" aria-label="ベット・レイズ後の合計額を入力"><div class="presets"><button data-size="min">最小</button><button data-size="half">½ポット</button><button data-size="pot">ポット</button><button data-size="all">オールイン</button></div></div><p class="action-helper">${betLabel}額は「このストリートで支払う合計」です。現在${l.paid}点を支払い済み。${l.raise_min < l.full_raise_min ? '最小レイズに満たないため、オールインのみ選べます。' : ''}</p>` : '<p class="action-helper">相手が全員オールイン、または短いオールインでレイズ権が再開していないため、追加レイズはできません。</p>'}`;
  $('fold').onclick = () => action('fold');
  $('call').onclick = () => action(l.can_check ? 'check' : 'call');
  if (l.can_raise) {
    let target = l.raise_min;
    const setAmount = value => {
      target = Math.max(l.raise_min, Math.min(l.raise_max, Math.round(Number(value) || l.raise_min)));
      $('raise-range').value = target; $('raise-input').value = target;
      $('raise').textContent = `${target === l.raise_max ? 'オールイン' : betLabel} ${target}点`;
    };
    $('raise-range').oninput = e => setAmount(e.target.value);
    $('raise-input').onchange = e => setAmount(e.target.value);
    $('raise').onclick = () => { setAmount($('raise-input').value); action('raise', target); };
    document.querySelectorAll('[data-size]').forEach(b => b.onclick = () => {
      const size = b.dataset.size;
      setAmount(size === 'min' ? l.raise_min : size === 'all' ? l.raise_max : l.current_bet + (game.pot + l.full_to_call) * (size === 'half' ? .5 : 1));
    });
  }
}
function action(name, target) { api('/api/action', {action:name, target, hand_number:game.hand_number, revision:game.revision}); }
function historyHTML(g, selectedIndex = -1) {
  let street = '';
  return g.history.map((h, i) => {
    const divider = h.street !== street ? `<div class="street-divider">${esc(h.street)}</div>` : '';
    street = h.street;
    const selectable = g.done && h.board !== undefined;
    const amount = h.action === 'レイズ' || h.action === 'ベット' ? `合計 ${h.target}点` : h.amount ? `${h.amount}点` : '';
    const contents = `<span class="history-name ${h.seat === 0 ? 'hero' : ''}">${esc(h.name)}</span><span>${esc(h.action)}</span><span class="history-amount">${amount}</span>`;
    return divider + (selectable ? `<button class="history-row selectable ${i === selectedIndex ? 'selected' : ''}" data-history="${i}" aria-pressed="${i === selectedIndex}">${contents}</button>` : `<div class="history-row">${contents}</div>`);
  }).join('');
}
function renderHistory() {
  $('review-status').textContent = game?.done ? '復習できます' : game ? '対戦中' : '待機中';
  $('review-intro').textContent = game?.done ? '行動を選ぶと、その時点の情報と判断記録を表示します。相手の手札は卓上で公開されています。' : '対戦中は履歴だけ。ハンド終了後に、相手の行動を選んで判断記録を読めます。';
  if (!game) {
    $('history').innerHTML = '<div class="empty-history">まだ記録はありません。<br>最初のハンドを始めましょう。</div>';
    $('decision').innerHTML = '<p class="muted">最初は「参加する手札」と「コールに必要な勝率」を意識するだけで十分です。</p>';
    return;
  }
  if (game.done && selected < 0) selected = game.history.findLastIndex(h => h.decision);
  $('history').innerHTML = historyHTML(game, selected);
  $('history').querySelectorAll('[data-history]').forEach(b => b.onclick = () => { const scroll = $('history').scrollTop; selected = Number(b.dataset.history); renderHistory(); $('history').scrollTop = scroll; });
  if (game.done && selected >= 0) $('decision').innerHTML = decisionHTML(game.history[selected]);
  else $('decision').innerHTML = '<p class="muted">判断記録はハンド終了後に開きます。対戦中に相手の情報が見えることはありません。</p>';
  if (!game.done) $('history').scrollTop = $('history').scrollHeight;
}
function decisionHTML(h) {
  const d = h.decision;
  if (!d) {
    const eligible = h.eligible_pot_after_call ?? h.pot_before + h.to_call;
    const need = h.to_call ? `<div class="notice">この判断でコールするなら、必要勝率は ${h.to_call} ÷ ${eligible} ＝ <strong>${pct(h.required_equity)}</strong>。分母はコール後に自分が獲得対象となるポットです。未コールの超過分は含めません。</div>` : '<p class="muted">この場面では、相手に払ってほしい弱い手、降ろしたい強い手、チェックする利点を考えてみましょう。</p>';
    return `<h3>あなたの ${esc(h.action)}</h3><p>当時の場：${h.board.length ? esc(h.board.map(cardText).join(' ')) : 'まだカードは出ていません'}</p>${need}<p class="limitation">あなたの行動を自動採点していません。相手の実際の手札を知った後も、当時分かっていた情報で振り返りましょう。</p>`;
  }
  return `<h3>${esc(h.name)}：${esc(d.purpose)}</h3><p class="mini-cards">手札 ${esc(d.known_hole.map(cardText).join(' '))}</p><p class="muted">当時の場：${d.known_board.length ? esc(d.known_board.map(cardText).join(' ')) : 'プリフロップ'}<br>${esc(d.position)} · 相手${d.opponents}人 · ${esc(d.style)}</p><p>${esc(d.reason)}</p><div class="decision-metrics"><div class="metric"><span>コールに必要な勝率</span><strong>${h.to_call ? pct(d.required_equity) : '支払いなし'}</strong></div><div class="metric"><span>参考勝率・48回試行</span><strong>${d.equity_estimate === null ? '算出なし' : '約' + pct(d.equity_estimate)}</strong></div></div>${d.features.flush_draw || d.features.straight_draw ? `<p class="muted">検出した改善の可能性：${[d.features.flush_draw ? 'フラッシュドロー' : '', d.features.straight_draw ? 'ストレートドロー' : ''].filter(Boolean).join('・')}。完成しても必ず勝つとは限りません。</p>` : ''}<p class="limitation">${esc(d.limitation)} 必要勝率はサイドポットの受取上限を補正しますが、参考勝率はポット別には推定していません。</p>`;
}
function renderHints() {
  $('hints').hidden = !hints; $('hints-toggle').setAttribute('aria-pressed', String(hints));
  $('hints-toggle').textContent = hints ? '判断のヒントを隠す' : '判断のヒントを表示';
  if (!hints) return;
  if (!game || game.done) { $('hints').textContent = '次のハンドでヒントを表示します。勝敗よりも、判断した時点での理由に注目しましょう。'; return; }
  const l = game.legal;
  $('hints').innerHTML = l?.to_call ? `コールの必要勝率：<strong>${l.to_call} ÷ ${l.eligible_pot_after_call} ＝ ${pct(l.required_equity)}</strong><br>分母はコール後に自分が獲得対象となるポットです。相手の手札候補に対して、その勝率がありそうか考えます。将来のベットや、各サイドポットを取る確率は別に検討します。` : 'チェックなら追加の支払いはありません。ベットするなら「弱い手から払ってもらう」「強い手を降ろす」のどちらを狙うか考えてみましょう。';
}
function saveHand() {
  if (!game?.done) return;
  if (local.saved.length >= 100) { showError('保存は100ハンドまでです。JSONで書き出した後、不要なハンドを削除してください。'); return; }
  const id = `${local.run}:${game.hand_number}`;
  if (!local.saved.some(s => s.id === id)) { local.saved.unshift({id, at:new Date().toISOString(), note:'', game:structuredClone(game)}); persist(); }
  render();
}
function renderSaved() {
  $('saved-list').innerHTML = local.saved.length ? local.saved.map(s => `<div class="saved-row"><button class="saved-select" data-save="${esc(s.id)}">${esc(new Date(s.at).toLocaleString('ja-JP'))} · HAND ${s.game.hand_number}<br><span class="${s.game.hero_net >= 0 ? 'positive' : 'negative'}">${signed(s.game.hero_net)}点</span> · ${esc(s.game.players[0].hole.map(cardText).join(' '))}</button><button class="delete-save" data-delete="${esc(s.id)}">削除</button></div>`).join('') : '<p>まだ保存されたハンドはありません。ハンド終了後に「このハンドを保存」を選んでください。</p>';
  $('saved-detail').innerHTML = '';
  $('saved-list').querySelectorAll('[data-save]').forEach(b => b.onclick = () => openSaved(b.dataset.save));
  $('saved-list').querySelectorAll('[data-delete]').forEach(b => b.onclick = () => {
    if (!confirm('この保存ハンドを削除しますか？')) return;
    local.saved = local.saved.filter(s => s.id !== b.dataset.delete); persist(); updateStats(); renderSaved(); if(game) renderActions();
  });
  $('export-saved').disabled = !local.saved.length;
}
function openSaved(id) {
  savedId = id;
  const saved = local.saved.find(s => s.id === id); if (!saved) return;
  const g = saved.game;
  $('saved-detail').innerHTML = `<div class="saved-review"><h3>HAND ${g.hand_number} · ${signed(g.hero_net)}点</h3><p>場：${esc(g.board.map(cardText).join(' ') || '全員フォールドで終了')}</p><p>${g.players.map(p => `${esc(p.name)}：${esc(p.hole.map(cardText).join(' '))}${p.folded ? '（フォールド）' : ''}`).join('<br>')}</p><div class="history" id="saved-history">${historyHTML(g)}</div><div class="decision" id="saved-decision">行動を選ぶと判断記録を表示します。</div><label for="saved-note">自分のメモ（自動保存）</label><textarea id="saved-note" maxlength="4000" placeholder="何が気になったか、次はどうしたいか">${esc(saved.note)}</textarea></div>`;
  $('saved-history').querySelectorAll('[data-history]').forEach(b => b.onclick = () => { $('saved-decision').innerHTML = decisionHTML(g.history[Number(b.dataset.history)]); $('saved-history').querySelectorAll('button').forEach(x => x.classList.toggle('selected', x === b)); });
  $('saved-note').oninput = e => { saved.note = e.target.value; persist(); };
  $('saved-detail').scrollIntoView({block:'nearest'});
}
function exportSaved() {
  const blob = new Blob([JSON.stringify({version:1, exported_at:new Date().toISOString(), saved:local.saved}, null, 2)], {type:'application/json'});
  const url = URL.createObjectURL(blob), a = document.createElement('a');
  a.href = url; a.download = `poker-hands-${new Date().toISOString().slice(0,10)}.json`; a.click(); setTimeout(() => URL.revokeObjectURL(url), 2000);
}
const glossary = [
  ['BB / SB', '大きい／小さい強制ベット。ここではBB＝2点、SB＝1点。100BBは200点です。'],
  ['BTN（ボタン）', 'ディーラー位置の目印。フロップ以降は最後に判断できます。2人卓ではBTNがSBを兼ね、プリフロップでは先に判断します。'],
  ['UTG / HJ / CO', '6人卓で最初に判断する席、その次、BTNの直前の席。後ろに多くの人がいる席ほど参加する手札を絞るのが基本です。'],
  ['チェック / コール / フォールド', '追加で払わず進む／相手のベットに同額まで払う／このハンドを降りる。チェックできるのは未払いのベットがないときです。'],
  ['ベット / レイズ', 'そのラウンドで最初に賭ける／すでにあるベットを増やす。画面の金額はそのストリートでの支払い合計です。'],
  ['フロップ / ターン / リバー', '最初に出る場の3枚／4枚目／最後の5枚目。それぞれの段階をストリートと呼びます。'],
  ['アウツ', '出れば勝ちにつながるカードの枚数。役が完成する枚数と同じとは限りません。重複や、完成しても負けるカードに注意します。'],
  ['ポットオッズ', 'コール額÷（現在のポット＋コール額）で必要勝率を求めます。サイドポットがある場合は自分が獲得できる範囲で考えます。'],
  ['EV（期待値）', '同じ条件で繰り返したときの平均的な増減。成功確率×成功時の利益＋失敗確率×失敗時の損失で考えます。'],
  ['バリュー / ブラフ / セミブラフ', '弱い手から払ってもらう狙い／強い手を降ろす狙い／降ろす狙いに加え、ドロー完成でも勝つ可能性があるベットです。'],
  ['レンジ / ドミネート', '相手が持ちうる手札の集合／同じペアを作ってもキッカーなどで負けやすい関係。例えばKJはAKに対してKが出ても苦しくなります。'],
  ['ナッツ', 'その場のカードで作れる最強の手。最強でも、相手が小さい額にしか払わないならオールインが最大の利益になるとは限りません。'],
  ['オールイン / サイドポット', '残りをすべて出すこと／持ちチップが違う人がオールインしたとき、受取資格ごとに分かれるポット。未コールの超過分は返却されます。'],
  ['GTO', '相手に戦略を知られても一方的に付け込まれにくい均衡戦略。このアプリのボットはGTOを解いていません。']
];
function nextDrill() {
  const type = Math.floor(Math.random() * 3);
  const pot = [400,600,800,1000,1200][Math.floor(Math.random() * 5)];
  const bet = Math.round(pot * [.25,.5,.75,1][Math.floor(Math.random() * 4)]);
  if (type === 0) {
    drill = {answer:100 * bet / (pot + 2 * bet), explanation:`${bet} ÷ (${pot}＋${bet}＋${bet}) × 100`};
    $('drill-kind').textContent = 'コールの必要勝率';
    $('drill-question').textContent = `もとのポットは${pot}点。相手が${bet}点をベットしました。あなたが${bet}点をコールするための必要勝率は何％ですか？ 追加ベットもサイドポットもないものとします。`;
  } else if (type === 1) {
    drill = {answer:100 * bet / (pot + bet), explanation:`${bet} ÷ (${pot}＋${bet}) × 100。降りれば＋${pot}点、コールされたら−${bet}点です。`};
    $('drill-kind').textContent = 'ブラフの損益分岐点';
    $('drill-question').textContent = `リバー。ポット${pot}点に${bet}点のブラフをします。コールされたら必ず負けます。相手が何％降りれば期待値がちょうどゼロになりますか？`;
  } else {
    const outs = [4,8,9,12,15][Math.floor(Math.random() * 5)];
    drill = {answer:100 * outs / 46, explanation:`見えているのは手札2枚＋場4枚。未知の46枚中${outs}枚が当たりなので、${outs} ÷ 46 × 100`};
    $('drill-kind').textContent = 'あと1枚の確率';
    $('drill-question').textContent = `ターンで、あなたの手札2枚と場の4枚だけが見えています。確実に勝てるアウツが${outs}枚あるとき、最後の1枚で引く確率は何％ですか？`;
  }
  $('drill-answer').value = ''; $('drill-answer').disabled = false; $('drill-form').querySelector('button').disabled = false; $('drill-result').textContent = ''; $('drill-answer').focus();
}
$('drill-form').onsubmit = e => {
  e.preventDefault(); const value = Number($('drill-answer').value), good = Math.abs(value - drill.answer) <= 1;
  $('drill-result').innerHTML = `<strong class="${good ? 'drill-good' : 'drill-again'}">${good ? '正解です（丸め誤差1ポイント以内）。' : '計算を確認しましょう。'}</strong><p>答えは約 <strong>${drill.answer.toFixed(1)}％</strong>。<br>${esc(drill.explanation)}</p>`;
  $('drill-answer').disabled = true; $('drill-form').querySelector('button').disabled = true;
};
$('drill-next').onclick = nextDrill;
$('drill-open').onclick = () => { $('drill-dialog').showModal(); nextDrill(); };
$('glossary').innerHTML = glossary.map(([term, meaning]) => `<dt>${esc(term)}</dt><dd>${esc(meaning)}</dd>`).join('');
$('glossary-open').onclick = () => $('glossary-dialog').showModal();
$('saved-open').onclick = () => { renderSaved(); $('saved-dialog').showModal(); };
$('export-saved').onclick = exportSaved;
$('new-open').onclick = () => $('settings-dialog').showModal();
$('start').onclick = () => { const seats = Number($('seat-count').value); $('settings-dialog').close(); api('/api/new', {seats}); };
$('hints-toggle').onclick = () => { hints = !hints; renderHints(); };
document.querySelectorAll('.close-dialog').forEach(b => b.onclick = () => b.closest('dialog').close());
render(); api('/api/state');
