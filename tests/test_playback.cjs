const assert = require('node:assert/strict');
const {buildSteps, actionLabel} = require('../web/playback.js');

const player = (stack, hole) => ({stack, hole, street_paid:0, total_paid:0, folded:false,last_action:'',hand_name:null});
const before = {hand_number:1,board:[],street:'プリフロップ',players:[player(100,[0,1]),player(100,[])],history:[],pot:0,actor:0,done:false,payouts:[],legal:{}};
const final = structuredClone(before);
final.done = true; final.board = [2,3,4,5,6]; final.street = 'リバー'; final.actor = null;
final.players[0].stack = 200; final.players[1].stack = 0; final.players[1].hole = [7,8];
final.history = [{name:'あなた',seat:0,action:'コール',amount:100,target:100,pot_before:100,board:[],street:'プリフロップ',decision:{hidden:'not for playback'}}];
final.pot = 200; final.payouts = [{amount:200}];

// An all-in action must not show winnings or future board cards before the deal steps.
const steps = buildSteps(before,[final]);
assert.deepEqual(steps.map(s=>s.kind),['action','board','board','board']);
assert.deepEqual(steps.map(s=>s.game.board.length),[0,3,4,5]);
assert.equal(steps[0].game.players[0].stack,0);
assert.equal(final.players[0].stack,200,'authoritative state must not be mutated');
for (const step of steps) {
  assert.equal(step.game.done,false);
  assert.deepEqual(step.game.players[1].hole,[]);
  assert.deepEqual(step.game.payouts,[]);
  assert.ok(step.game.history.every(h=>!h.decision));
}
assert.equal(actionLabel({name:'Mugi',action:'レイズ',target:6,amount:6}),'Mugi：レイズ 合計6点');
assert.equal(actionLabel({name:'あなた',action:'コール',amount:4}),'あなた：コール 4点');

const folded = structuredClone(before);
folded.history = [{name:'相手',seat:1,action:'フォールド',amount:0,target:0,pot_before:0,board:[],street:'プリフロップ'}];
folded.done = true; folded.players[1].hole = [7,8]; folded.players[1].folded = true;
const foldStep = buildSteps(before,[folded])[0];
assert.equal(foldStep.game.players[1].folded,true);
assert.deepEqual(foldStep.game.players[1].hole,[]);
assert.deepEqual(buildSteps(null,[before]).map(s=>s.kind),['deal']);

// Player folds: skip every remaining opponent action and runout, while the
// server's final result and full review history remain untouched.
const heroFold = structuredClone(final);
heroFold.players[0].folded = true;
heroFold.history = [
  {name:'あなた',seat:0,action:'フォールド',amount:0,target:0,pot_before:100,board:[],street:'プリフロップ'},
  ...final.history,
];
const preserved = structuredClone(heroFold);
assert.deepEqual(buildSteps(before,[folded,heroFold]),[]);
assert.deepEqual(heroFold,preserved);
assert.equal(buildSteps(before,[folded]).length,1,'an opponent fold must still animate');
assert.ok(buildSteps(before,[final]).length > 0,'playing to showdown must still animate');
console.log('Playback: player-fold skip, opponent animation, action order, runout, privacy, pre-payout stacks, and immutable snapshots passed.');

const practice = structuredClone(before);
practice.practice_mode = 'postflop'; practice.board = [2,3,4]; practice.street = 'フロップ';
const practiceSteps = buildSteps(null,[practice]);
assert.equal(practiceSteps.length,1);
assert.equal(practiceSteps[0].label,'フロップから開始');
assert.equal(practiceSteps[0].game.board.length,3);
assert.equal(actionLabel({position:'HJ',name:'Mugi',action:'レイズ',target:6,amount:6}),'HJ：レイズ 合計6点');
