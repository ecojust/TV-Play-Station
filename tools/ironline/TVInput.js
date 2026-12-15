// Adapter for Android TV's canonical Gamepad input or a standard browser pad.
// No native pointer lock is required for a controller.
const zero = () => Array(17).fill(false);
const axis = n => Number.isFinite(n) && Math.abs(n)>.20 ? Math.sign(n)*(Math.min(Math.abs(n),1)-.20)/.80 : 0;
const actions = [[0,'jump'],[2,'reload'],[4,'interact'],[5,'sprint'],[6,'aim'],[7,'fire'],[8,'map'],[10,'sprint'],[11,'crouch'],[12,'scoreboard'],[13,'prone'],[14,'fireMode'],[15,'laser']];
function pad() {
  try { return Array.from(navigator.getGamepads?.() || []).find(p=>p?.connected && p.mapping==='standard' && p.axes.length>=4 && p.buttons.length>=17); }
  catch { return null; }
}
export function installTVInput(game) {
  const {input, menu} = game;
  let current, baseline=zero(), active='', pendingNeutral=true, held=new Map(), selected, direction='', next=0, slot=1;
  const native=()=>typeof window.TVHost?.exitGame==='function';
  input.prefersVirtual=()=>native() || !!pad();
  function release(){
    for(const code of held.values())input._release(code);
    held.clear(); pendingNeutral=true;
  }
  function pause(){
    if(!input.virtualCapture || !game.started || menu.isOpen) return;
    release(); input.unlock(); game.paused=true; game.audio?.pausePendingActions?.(); menu.open(true);
  }
  function back(){
    if(menu.el.inert) {
      dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',code:'Escape'}));
      return;
    }
    if(!menu.isOpen) { pause(); return; }
    if(menu.page!=='home'){ menu.action('home'); return; }
    if(menu.paused){ void menu.play('resume'); return; }
    window.TVHost?.exitGame?.();
  }
  // A gamepad's synthetic click does not always unlock Web Audio in Chromium.
  // Provide a real click/DPAD-ENTER target when needed rather than silently muting.
  const sound=document.createElement('button');
  sound.className='tv-audio';sound.type='button';sound.textContent='开启声音';sound.hidden=true;
  const ensureSound=()=>{game.audio?.init?.();game.audio?.resume?.();};
  sound.addEventListener('click', ensureSound);
  document.body.append(sound);
  addEventListener('blur',()=>{release();pause();});
  addEventListener('pagehide',release);
  document.addEventListener('visibilitychange',()=>{if(document.hidden){release();pause();}});
  addEventListener('keydown',e=>{
    if(!e.repeat&&(e.key==='Escape'||e.key==='BrowserBack')&&(native()||input.virtualCapture)){
      e.preventDefault();back();
    }
  });
  function menuControls(isEdge, move) {
    if(menu.el.inert) return;
    const nodes=[...menu.el.querySelectorAll('button:not([disabled]),input:not([disabled]),select:not([disabled])')];
    if(!sound.hidden)nodes.push(sound);
    const visible=nodes.filter(el=>!el.closest('[inert],[hidden]')&&el.getClientRects().length&&getComputedStyle(el).visibility==='visible');
    if(!visible.length)return;
    let i=visible.indexOf(selected);
    if(i<0)i=Math.max(visible.indexOf(document.activeElement),0);
    const current=visible[i];
    if(move&&current.matches('input[type=range],select')&&(move==='left'||move==='right')){
      const step=move==='right'?1:-1;
      if(current.tagName==='SELECT')current.selectedIndex=Math.max(0,Math.min(current.options.length-1,current.selectedIndex+step));
      else if(step>0)current.stepUp();else current.stepDown();
      current.dispatchEvent(new Event('input',{bubbles:true}));current.dispatchEvent(new Event('change',{bubbles:true}));
    }else if(move)i=(i+visible.length+(['left','up'].includes(move)?-1:1))%visible.length;
    const picked=visible[i];
    if(picked!==selected){
      selected?.removeAttribute('data-tv-focus'); selected=picked;
      selected.setAttribute('data-tv-focus','');selected.focus({preventScroll:true});selected.scrollIntoView({block:'nearest',inline:'nearest'});
    }
    if(isEdge(0)&&selected.matches('button,input[type=checkbox]')) selected.click();
  }
  return {update(dt){
    const p=!document.hidden&&pad(), id=p ? p.id+':'+p.index : '', now=performance.now();
    const scene=menu.isOpen ? 'menu:'+menu.page+':'+menu.paused : input.virtualCapture&&game.started&&!game.paused ? 'play' : 'idle';
    const buttons=p ? zero().map((_,i)=>!!(p.buttons[i]?.pressed||p.buttons[i]?.value>.45)) : zero();
    const [x,y,rx,ry]=p ? p.axes.slice(0,4).map(axis) : [0,0,0,0];
    const changed=id!==current || active!==scene;
    if(changed){
      release();selected?.removeAttribute('data-tv-focus');selected=null;
      if(current&&!id&&scene==='play')pause();
      current=id;active=scene;baseline=buttons.slice();direction='';
    }
    sound.hidden=!(p && game.audio?.ctx?.state==='suspended');
    const edge=i=>!changed && buttons[i] && !baseline[i];
    const dial=buttons[12]||Math.min(y,ry)<-.5?'up':buttons[13]||Math.max(y,ry)>.5?'down':
      buttons[14]||Math.min(x,rx)<-.5?'left':buttons[15]||Math.max(x,rx)>.5?'right':'';
    let move='';
    if(dial!==direction){direction=dial;next=now+320;if(!changed)move=dial;}
    else if(dial&&now>=next){next=now+130;move=dial;}
    if(!p){ baseline=buttons;return; }
    if(edge(9)){if(menu.isOpen&&menu.paused)void menu.play('resume');else pause();baseline=buttons;return;}
    if(menu.isOpen){if(edge(1))back();else menuControls(edge,move);baseline=buttons;return;}
    if(scene==='play'){
      if(pendingNeutral&&!buttons.some(Boolean)&&!x&&!y&&!rx&&!ry)pendingNeutral=false;
      if(!pendingNeutral){
        if(edge(1)){pause();baseline=buttons;return;}
        const wanted=new Set();
        for(const [i,name] of actions)if(buttons[i])wanted.add(name);
        for(const [a,amount] of [['left',-x],['right',x],['forward',-y],['back',y]])if(amount>.19)wanted.add(a);
        if(edge(3)){slot=slot===1?2:1;wanted.add('slot'+slot);}
        input.mouseDX+=rx*Math.min(dt,.05)*610;
        input.mouseDY+=ry*Math.min(dt,.05)*470;
        if(input.wasCleared)held.clear();
        for(const [a,code] of held)if(!wanted.has(a)){input._release(code);held.delete(a);}
        for(const a of wanted){const code=input.bindings[a]?.[0];if(code&&!held.has(a)){input._press(code,now);held.set(a,code);}}
      }
    }else release();
    baseline=buttons;
  }};
}
