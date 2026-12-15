const invoke = window.__TAURI__?.core?.invoke;
const cards = Array.from(document.querySelectorAll("[data-game]"));
const notice = document.querySelector("#notice");
const padLabel = document.querySelector("#pad");
let busy = false;
let operated = false;
let prior = "";
let stepAt = 0;
let buttons = [];
const enabled = () => cards.flatMap(card => Array.from(card.querySelectorAll("button:not(:disabled)")));
function padFocus(node) {
  document.querySelectorAll("[data-pad-focus]").forEach(el => el.removeAttribute("data-pad-focus"));
  if (node) {
    node.dataset.padFocus = "";
    node.focus({preventScroll:true});
  }
}
async function refresh() {
  await Promise.all(cards.map(async card => {
    const ready = await invoke("installed", {game:card.dataset.game});
    card.querySelector(".status").textContent = ready ? "已导入，可离线游玩" : "尚未导入原版包";
    card.querySelector("[data-play]").disabled = !ready;
    card.querySelector("[data-import]").textContent = ready ? "重新导入" : "导入 ZIP";
  }));
}
for (const card of cards) {
  card.addEventListener("click", async event => {
    const button = event.target.closest("button");
    if (!button || busy || !invoke) return;
    busy = true;
    const game = card.dataset.game;
    try {
      if (button.hasAttribute("data-import")) {
        notice.textContent = "选择 ZIP 后将校验并导入。大型原版资源可能需要一点时间。";
        const imported = await invoke("import_game", {game});
        await refresh();
        notice.textContent = imported ? "导入完成，可以启动游戏。" : "";
      } else {
        notice.textContent = "正在启动…";
        await invoke("launch_game", {game});
        notice.textContent = "";
      }
    } catch (e) { notice.textContent = String(e); }
    finally { busy = false; }
  });
}
function move(direction, gamepad) {
  const targets = enabled();
  if (!targets.length) return;
  const from = document.activeElement;
  const i = targets.indexOf(from);
  let picked;
  if (i < 0) picked = targets[0];
  else if (Math.abs(direction) === 2) {
    const next = (cards.indexOf(from.closest("[data-game]")) + 1) % cards.length;
    picked = cards[next].querySelector("button:not(:disabled)");
  } else picked = targets[(i + direction + targets.length) % targets.length];
  if (gamepad) padFocus(picked);
  else picked?.focus();
}
document.addEventListener("pointerdown", () => padFocus(null));
document.addEventListener("keydown", event => {
  padFocus(null);
  const direction = {ArrowLeft:-1,ArrowRight:1,ArrowUp:-2,ArrowDown:2}[event.key];
  if (!direction) return;
  event.preventDefault();
  if (!busy) move(direction, false);
});
function poll(now) {
  requestAnimationFrame(poll);
  let pad;
  if (!document.hidden && document.hasFocus()) {
    try { pad = Array.from(navigator.getGamepads?.() || []).find(p => p?.connected && p.mapping === "standard"); } catch {}
  }
  const id = pad ? pad.id + ":" + pad.index : "";
  const label = pad ? "手柄已连接" : "未检测到手柄";
  if (padLabel.textContent !== label) padLabel.textContent = label;
  if (!pad) {
    if (prior) padFocus(null);
    operated = false; prior = ""; buttons = []; return;
  }
  const pressed = Array.from({length:16}, (_, i) => Boolean(pad.buttons[i]?.pressed || pad.buttons[i]?.value > .55));
  if (id !== prior) {
    operated = false; prior = id; buttons = pressed; return;
  }
  const axis = i => (Math.abs(pad.axes[i] || 0) >= Math.abs(pad.axes[i+2] || 0) ? pad.axes[i] : pad.axes[i+2]) || 0;
  const x = axis(0), y = axis(1);
  const direction = pressed[12] ? -2 : pressed[13] ? 2 : pressed[14] ? -1 : pressed[15] ? 1 :
    Math.max(Math.abs(x), Math.abs(y)) < .55 ? 0 : Math.abs(y) > Math.abs(x) ? 2 * Math.sign(y) : Math.sign(x);
  if (!busy && direction && now >= stepAt) { move(direction, true); operated = true; stepAt = now + 180; }
  if (!direction) stepAt = now;
  if (!busy && pressed[0] && !buttons[0]) {
    const selected = enabled().includes(document.activeElement) ? document.activeElement : null;
    if (!operated || !selected) { padFocus(selected || enabled()[0]); operated = true; }
    else selected.click();
  }
  if (pressed[1] && !buttons[1] && !busy) { notice.textContent = ""; padFocus(null); operated = false; }
  buttons = pressed;
}
if (invoke) refresh().catch(e => { notice.textContent = String(e); });
else notice.textContent = "请在 Tauri 桌面客户端中打开游戏库。";
requestAnimationFrame(poll);
