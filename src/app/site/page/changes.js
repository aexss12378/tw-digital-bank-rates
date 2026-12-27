// 投進、拿出、復原，以及改變後重畫整頁。

/** @type {(bank: PageBank, box: HTMLInputElement) => void} */
function toggle(bank, box) {
  const from = box.getBoundingClientRect();
  const added = box.checked;
  const before = mine[bank.id];
  const place = jarOrder.indexOf(bank.id);
  if (added) {
    mine[bank.id] = putIn(bank, viewOf(bank), TODAY);
    noteUntil(bank);
    jarOrder.unshift(bank.id);
    plan.skip = plan.skip.filter(id => id !== bank.id);
  }
  else delete mine[bank.id];
  offerUndo(`${bank.account} ${added ? "投進小豬了" : "拿出來了"}`, () => {
    // 連同之前填的金額一起放回原本的位置。
    if (before) {
      mine[bank.id] = before;
      jarOrder.splice(place, 0, bank.id);
    } else delete mine[bank.id];
    changed($("ranking"));
    $("said").textContent = `已復原，${bank.account} ${before ? "在" : "不在"}撲滿裡`;
    [...cards.values()].find(c => c.isConnected && !c.hidden && c.contains(box))?.querySelector(".coin input").focus({ preventScroll: true });
  }, added ? "已投進" : "已拿出");
  if (added) saveCoin(bank, from);
  changed($("ranking"));
  if (added && document.body.dataset.tab !== "mine") $("tabs").querySelector("[data-go=mine]").classList.add("news");
  // 卡片正在換位置，這時候再點會按到別家。
  document.body.classList.add("moving");
  setTimeout(() => document.body.classList.remove("moving"), 700);
  const o = added && chosen(bank);
  $("said").textContent = !added ? `已從撲滿拿出 ${bank.account}`
    : o ? `${bank.account} 已放進撲滿，改看舊戶 ${headline(o)}` : `${bank.account} 目前沒有舊戶優惠。剛開戶的話，在撲滿下方改選新戶方案`;
  const card = cards.get(bank.id);
  if (!card?.isConnected) return;
  card.querySelector(".coin input").focus({ preventScroll: true });
  card.scrollIntoView({ block: "nearest" });
}

/** @type {(bank: PageBank) => void} */
function takeOut(bank) {
  const before = mine[bank.id];
  const place = jarOrder.indexOf(bank.id);
  delete mine[bank.id];
  offerUndo(`${bank.account} 拿出來了`, () => {
    mine[bank.id] = before;
    jarOrder.splice(place, 0, bank.id);
    changed();
    $("said").textContent = `已復原，${bank.account} 在撲滿裡`;
  }, "已拿出");
  changed();
  $("said").textContent = `已從撲滿拿出 ${bank.account}`;
  jars.get(jarOrder[Math.min(place, jarOrder.length - 1)])?.querySelector(".pick:enabled, .calendar:not([hidden]), .start:not([hidden]), .amount input").focus({ preventScroll: true });
}

let undo = null, undoTimer = 0;
// 手機的訊息條要放小豬和金額，位置不夠時用 short。
/** @type {(text: string, action: () => void, short?: string) => void} */
function offerUndo(text, action, short = text) {
  undo = action;
  $("undo-text").textContent = isPigAway() ? short : text;
  $("undo").classList.toggle("with-pig", isPigAway());
  $("undo").hidden = false;
  clearTimeout(undoTimer);
  const close = () => {
    // 正要按的時候不收起來。
    if ($("undo").matches(":hover, :focus-within")) undoTimer = setTimeout(close, 2000);
    else $("undo").hidden = true;
  };
  undoTimer = setTimeout(close, 4000);
}

// 重新排名後，讓每張卡從原本的位置滑到新位置。
// still 是要留在原位的那一區：第一次投幣時上面會多出存摺，不能把正在看的排名往下推。
/** @type {(still?: HTMLElement | null) => void} */
function changed(still = null) {
  const top = still?.getBoundingClientRect().top;
  const before = new Map([...cards.values()].filter(c => c.isConnected && !c.hidden).map(c => [c, c.getBoundingClientRect().top]));
  save();
  renderRanking();
  renderJars();
  if (still && scrollY > 0) {
    // 有的瀏覽器會自己補捲動，先關掉才不會補兩次。
    const root = document.documentElement;
    root.style.overflowAnchor = "none";
    scrollBy({ top: still.getBoundingClientRect().top - top, behavior: "instant" });
    requestAnimationFrame(() => requestAnimationFrame(() => { root.style.overflowAnchor = ""; }));
  }
  if (calm.matches) return;
  for (const [card, top] of before) {
    if (!card.isConnected || card.hidden) continue;
    const distance = top - card.getBoundingClientRect().top;
    if (distance) card.animate([{ transform: `translateY(${distance}px)` }, { transform: "none" }], { duration: 350, easing: "ease-out" });
  }
}
