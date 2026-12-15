// Android TV controls for the fictional Tiger Vanguard boss encounter.
// The host publishes W3C standard-mapped controls through the local Gamepad API.
const A=0,B=1,X=2,Y=3,LB=4,RB=5,LT=6,RT=7,SELECT=8,START=9,L3=10,R3=11,UP=12,DOWN=13,LEFT=14,RIGHT=15;
const actions=new Map([[A,'Space'],[X,'KeyR'],[Y,'KeyQ'],[LB,'KeyV'],[RB,'ControlLeft'],
  [LT,'Mouse2'],[RT,'Mouse0'],[SELECT,'KeyH'],[L3,'ShiftLeft'],[R3,'KeyQ'],
  [UP,'Digit1'],[DOWN,'Digit2'],[LEFT,'Digit3'],[RIGHT,'Digit4']]);
const axis=v=>Number.isFinite(v)&&Math.abs(v)>.14?Math.sign(v)*(Math.min(1,Math.abs(v))-.14)/.86:0;

export function attachTigerTv(game) {
  const menu=document.createElement('div');
  menu.className='tv-tiger-pause';
  menu.hidden=true;
  menu.innerHTML='<div role="dialog" aria-label="暂停"><h2>已暂停</h2><button>继续战斗</button><button>返回游戏库</button></div>';
  document.body.append(menu);
  const [resumeButton,exitButton]=menu.querySelectorAll('button');
  const style=document.createElement('style');
  style.textContent=`
    .tv-tiger-pause:not([hidden]){position:fixed;inset:0;z-index:1000;display:grid;place-items:center;
      background:#000a;color:#fff3d1;font:24px/1.5 system-ui;text-align:center}
    .tv-tiger-pause [role=dialog]{padding:28px 45px;background:#201e1a;border:1px solid #c7ae78}
    .tv-tiger-pause button{display:block;margin:16px auto;width:280px;padding:8px 16px;
      background:#3d3426;color:inherit;border:1px solid #ae9364;font:inherit}
    .tv-tiger-pause button:focus{outline:4px solid #ffe08c;outline-offset:2px}
    #load-start,#tv-enter-hint{font-size:max(1.5rem,2vw)}
    #tv-enter-hint{margin:.5em;text-align:center;color:#f9d49a;font:1.2rem system-ui}
  `;
  document.head.append(style);
  const hint=document.createElement('p');
  hint.id='tv-enter-hint';
  hint.hidden=true;
  document.querySelector('#loading')?.append(hint);
  let held=new Set(), previous=null, selected=0, menuAxis=0, lastAt=0;
  function release() {
    for(const code of held)game.input.up(code);
    held=new Set();
    game.input.setStick(0,0);
  }
  function navigate(i) {
    selected=(i+2)%2;
    [resumeButton, exitButton][selected].focus({preventScroll:true});
  }
  function pause() {
    if(game.state!=='fight'||game.paused)return;
    release();game.input.reset();game.paused=true;menu.hidden=false;navigate(0);
    game.audio?.ctx?.suspend()?.catch(()=>{});
  }
  function resume() {
    menu.hidden=true;game.paused=false;game.input.reset();game.timer.reset();
    try { game.audio?.unlock(); } catch {}
  }
  function exit() {
    release();
    try { globalThis.TVHost?.exitGame(); } catch {}
  }
  resumeButton.onclick=resume;exitButton.onclick=exit;
  addEventListener('blur',()=>{previous=null;release();});
  addEventListener('pagehide',()=>{previous=null;release();});
  document.addEventListener('visibilitychange',()=>{if(document.hidden){previous=null;release();pause();}});
  document.addEventListener('keydown',e=>{
    if(e.repeat)return;
    if(e.code==='Escape'){if(game.paused)resume();else if(game.state==='fight')pause();else exit();}
    if(game.paused&&e.code==='Enter'){e.preventDefault();e.stopImmediatePropagation();(selected?exit:resume)();}
  },true);
  function poll(now) {
    requestAnimationFrame(poll);
    const startLabel=game.state==='ready'?'A 开始战斗 · B 返回游戏库':game.loadError?'B 返回游戏库':'';
    if(hint.textContent!==startLabel)hint.textContent=startLabel;
    hint.hidden=!startLabel;
    const dt=Math.min(2.5,(now-lastAt)/16.7);lastAt=now;
    let pad=null;
    if(!document.hidden && document.hasFocus()){
      try{pad=Array.from(navigator.getGamepads?.()??[]).find(p=>p?.connected&&p.mapping==='standard');}catch{}
    }
    if(!pad){release();previous=null;return;}
    const phase=game.paused?'pause':game.state;
    const id=`${pad.index}:${pad.id}:${phase}`, prev=previous?.id===id?previous.buttons:null;
    const bp=Array.from({length:17},(_,i)=>Boolean(pad.buttons[i]?.pressed||pad.buttons[i]?.value>.55));
    const fresh=i=>prev&&!prev[i]&&bp[i];
    const [x,y,rx,ry]=Array.from({length:4},(_,i)=>axis(pad.axes[i]));
    previous={id,buttons:bp};

    if(fresh(B)){
      if(game.paused)resume();else if(game.state==='fight')pause();else exit();
      return;
    }
    if(fresh(START)&&game.state==='fight'){if(game.paused)resume();else pause();return;}
    if(phase==='pause'){
      const vy=Number(bp[DOWN])-Number(bp[UP]) || (Math.abs(y)>Math.abs(ry)?y:ry);
      const direction=Math.abs(vy)>.55?Math.sign(vy):0;
      if(direction&&direction!==menuAxis)navigate(selected+direction);
      menuAxis=direction;
      if(fresh(A))(selected?exit:resume)();
      return;
    }
    menuAxis=0;
    if(game.state!=='fight'){
      release();
      if(fresh(A)){
        if(game.state==='ready')game.tvStart?.();
        else if(game.state==='victory'||game.state==='defeat')game.restart();
      }
      return;
    }
    game.input.setStick(x,-y);
    if(rx||ry)game.input.look(rx*15*dt,ry*13*dt);
    const want=new Set();
    for(const [i,code] of actions)if(bp[i]&&(fresh(i)||held.has(code)))want.add(code);
    for(const code of held)if(!want.has(code))game.input.up(code);
    for(const code of want)if(!held.has(code))game.input.down(code);
    held=want;
  }
  requestAnimationFrame(poll);
}
