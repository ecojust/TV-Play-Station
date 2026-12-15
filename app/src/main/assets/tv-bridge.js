/* Original game code receives standard browser gamepads; the Android remote and controller use TVHost.exitGame(). */
(() => {
  'use strict';
  if (typeof window.TVHost === 'undefined') return;
  const nativeGet = navigator.getGamepads?.bind(navigator);
  const axes = new Array(4).fill(0);
  const buttons = Array.from({length:17}, () => ({value:0, pressed:false, touched:false}));
  const pad = {id:'TV Play Station Native Controller',index:0,mapping:'standard',connected:false,timestamp:0,axes,buttons};
  let owned = false;
  function signal(type) {
    const event=new Event(type);
    Object.defineProperty(event,'gamepad',{value:pad});
    window.dispatchEvent(event);
  }
  Object.defineProperty(navigator,'getGamepads',{configurable:true,value:()=>{
    if (owned) return [pad.connected ? pad : null, null, null, null];
    try { return nativeGet?.() || [null,null,null,null]; } catch { return [null,null,null,null]; }
  }});
  window.__tvSetPad = state => {
    const was = pad.connected;
    if(state) owned = true;
    pad.connected = !!state;
    pad.timestamp = performance.now();
    for(let i=0;i<4;i++) axes[i]=Number.isFinite(state?.axes?.[i])?Math.max(-1,Math.min(1,state.axes[i])):0;
    for(let i=0;i<17;i++){
      const value=Number.isFinite(state?.buttons?.[i])?Math.max(0,Math.min(1,state.buttons[i])):0;
      buttons[i].value=value;
      buttons[i].pressed=value>=.5;
      buttons[i].touched=value>0;
    }
    if(was!==pad.connected) signal(pad.connected?'gamepadconnected':'gamepaddisconnected');
  };
  window.addEventListener('pagehide',()=>window.__tvSetPad(null));
  window.TVHost.ready();
})();
