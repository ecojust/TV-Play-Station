import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createContext,runInContext} from 'node:vm';
const code=readFileSync(new URL('../app/src/main/assets/tv-bridge.js',import.meta.url),'utf8');

test('gamepad starts native only when present, supports axes, triggers and disconnect',()=>{
  const callbacks={},names=[];
  let ready=0;
  const browser={id:'browser'};
  const ctx={navigator:{getGamepads:()=>[browser]}, TVHost:{ready(){ready++;}}, performance:{now:()=>25},
    addEventListener:(name,fn)=>callbacks[name]=fn, dispatchEvent:event=>names.push(event.type), Event};
  ctx.window=ctx;
  runInContext(code,createContext(ctx));
  assert.equal(ready,1);
  assert.equal(ctx.navigator.getGamepads()[0],browser);
  ctx.__tvSetPad({axes:[.24,-.91,2,-.30],buttons:[1,0,0,0,0,0,.4,1]});
  const p=ctx.navigator.getGamepads()[0];
  assert.equal(p.mapping,'standard');assert.equal(p.axes.join(','),'0.24,-0.91,1,-0.3');
  assert.equal(p.buttons.length,17);assert.equal(p.buttons[0].pressed,true);assert.equal(p.buttons[6].value,.4);
  assert.equal(p.buttons[6].pressed,false);assert.equal(p.buttons[7].pressed,true);
  assert.deepEqual(names,['gamepadconnected']);
  callbacks.pagehide();assert.equal(ctx.navigator.getGamepads()[0],null);assert.equal(p.axes.every(v=>v===0),true);
  assert.deepEqual(names,['gamepadconnected','gamepaddisconnected']);
});

test('ordinary browser without TVHost keeps its own Gamepad API',()=>{
  const getGamepads=()=>[];
  const ctx={navigator:{getGamepads}};ctx.window=ctx;
  runInContext(code,createContext(ctx));
  assert.equal(ctx.navigator.getGamepads,getGamepads);
});
