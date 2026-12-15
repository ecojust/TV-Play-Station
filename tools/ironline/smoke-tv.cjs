// Start a local HTTP server for an unpacked, user-authorized TV ZIP.
// PLAYWRIGHT_CORE points at a local playwright-core installation; CHROMIUM selects the executable.
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const url = new URL(process.argv[2] || 'http://127.0.0.1:18980/');
(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM || '/usr/bin/chromium',
    args:['--no-sandbox','--disable-dev-shm-usage','--use-angle=swiftshader','--enable-unsafe-swiftshader','--autoplay-policy=no-user-gesture-required','--no-proxy-server']});
  try{
    const p=await browser.newPage({viewport:{width:854,height:480},reducedMotion:'reduce'});
    const failures=[];
    await p.route(u=>u.origin!==url.origin,r=>{failures.push(r.request().url());return r.abort();});
    p.on('pageerror',e=>failures.push(e.message));
    p.on('response',r=>{if(r.status()>=400&&!r.url().endsWith('/favicon.ico'))failures.push(r.status()+':'+r.url());});
    await p.addInitScript(()=>{
      window.TVHost={exitGame:()=>window.tvExited=true};
      window.tvPad={connected:true, buttons:[],axes:[0,0,0,0]};
      navigator.getGamepads=()=>tvPad.connected?[{
        id:'Android TV test pad',index:0,connected:true,mapping:'standard',axes:tvPad.axes,
        buttons:Array.from({length:17},(_,i)=>({pressed:tvPad.buttons.includes(i),value:Number(tvPad.buttons.includes(i))}))
      }]:[];
    });
    const press=async (i, condition)=>{
      await p.evaluate(i=>tvPad.buttons=[i],i);
      if(condition) await p.waitForFunction(condition,null,{polling:100,timeout:100000});else await p.waitForTimeout(150);
      await p.evaluate(()=>tvPad.buttons=[]);
      await p.waitForTimeout(180);
    };
    await p.goto(url.href,{waitUntil:'domcontentloaded'});
    await p.locator('#menu.on [data-tv-focus]').waitFor({timeout:120000});
    const boot = await p.evaluate(()=>({gl:!!__game.renderer.renderer.getContext(),quality:__game.settings.quality}));
    assert.equal(boot.gl,true); console.log('WebGL menu ready', boot);
    await press(13,()=>!!document.querySelector('[data-act=control][data-tv-focus]'));
    await press(13,()=>!!document.querySelector('[data-act=ffa][data-tv-focus]'));
    await press(13,()=>!!document.querySelector('[data-act=range][data-tv-focus]'));
    await press(0,()=>__game.started&&!__game.paused&&__game.input.virtualCapture);
    console.log('A enters original game / practice', await p.evaluate(()=>__game.mode.name));
    await p.evaluate(()=>{window.baseYaw=__game.player.yaw; tvPad.axes=[0,-.78,.8,0];});
    await p.waitForFunction(()=>__game.input.is('forward') && Math.abs(__game.player.yaw-baseYaw)>.02,null,{timeout:20000,polling:100});
    await p.evaluate(()=>tvPad.axes=[0,0,0,0]);
    await p.waitForFunction(()=>!__game.input.is('forward'));
    await press(1,()=>__game.paused&&__game.menu.isOpen);
    await press(1,()=>!__game.paused&&!__game.menu.isOpen);
    await p.evaluate(()=>tvPad.connected=false);
    await p.waitForFunction(()=>__game.paused&&__game.menu.isOpen);
    await p.evaluate(()=>tvPad.connected=true);
    await p.locator('#menu.on [data-tv-focus]').waitFor();
    await p.locator('[data-act=leave]').click();
    await press(1,()=>window.tvExited===true);
    assert.deepEqual(failures,[]);
    console.log('TV standard 4 axes, menu focus, confirm/back, pause/resume, unplug and exit passed.');
  }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
