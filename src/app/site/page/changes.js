// 投進、拿出、復原，以及改變後重畫整頁。

// 記下這一家現在的樣子，回傳的動作會把它放回去：金額、方案、原本的位置、是不是舊戶。
/** @type {(bank: PageBank) => () => void} */
function remember({ id }) {
  const before = mine[id], place = jarOrder.indexOf(id), wasPast = past.includes(id), skipped = plan.skip.includes(id);
  return () => {
    jarOrder = jarOrder.filter(item => item !== id);
    if (before) {
      mine[id] = before;
      jarOrder.splice(place, 0, id);
    } else delete mine[id];
    if (past.includes(id) !== wasPast) setPast(id, wasPast);
    plan.skip = [...plan.skip.filter(item => item !== id), ...(skipped ? [id] : [])];
  };
}
/** @type {(bank: PageBank) => void} */
function lookAtCard(bank) {
  const card = cards.get(bank.id);
  if (!card?.isConnected) return;
  card.querySelector(".coin input").focus({ preventScroll: true });
  card.scrollIntoView({ block: "nearest" });
}

/** @type {(bank: PageBank, box: HTMLInputElement) => void} */
function toggle(bank, box) {
  const from = box.getBoundingClientRect();
  const added = box.checked;
  const putBack = remember(bank);
  if (added) {
    mine[bank.id] = putIn(bank, viewOf(bank), TODAY);
    noteUntil(bank);
    jarOrder.unshift(bank.id);
    plan.skip = plan.skip.filter(id => id !== bank.id);
  }
  else delete mine[bank.id];
  const o = added ? chosen(bank) : null;
  // 用的是新戶優惠時，不一定猜得對，所以寫出來，已經是舊戶的人馬上可以改。
  const asNew = o?.audience === "new" ? `先當新戶算 ${percent(topRate(o))}%` : "";
  offerUndo(`${bank.account} ${asNew || (added ? "投進小豬了" : "拿出來了")}`, () => {
    putBack();
    changed($("ranking"));
    $("said").textContent = `已復原，${bank.account} ${added ? "不在" : "在"}撲滿裡`;
    [...cards.values()].find(c => c.isConnected && !c.hidden && c.contains(box))?.querySelector(".coin input").focus({ preventScroll: true });
  }, asNew || (added ? "已投進" : "已拿出"), asNew ? () => becomeExisting(bank) : null);
  if (added) saveCoin(bank, from);
  changed($("ranking"));
  if (added && document.body.dataset.tab !== "mine") $("tabs").querySelector("[data-go=mine]").classList.add("news");
  // 卡片正在換位置，這時候再點會按到別家。
  document.body.classList.add("moving");
  setTimeout(() => document.body.classList.remove("moving"), 700);
  $("said").textContent = !added ? `已從撲滿拿出 ${bank.account}`
    : `${bank.account} 已放進撲滿，${asNew || (o ? planName(o) : noPlan(bank))}`;
  lookAtCard(bank);
}
// 小豬裡這一家現在沒有方案可用的原因。
/** @type {(bank: PageBank) => string} */
function noPlan(bank) {
  const view = viewOf(bank), next = nextStart(forView(bank, view));
  if (next) return `${view === "existing" ? "舊戶優惠 " : ""}${startText(next)}`;
  return view === "existing" ? "舊戶沒有優惠" : "目前沒有優惠";
}

// 投進去時先當新戶算；按「我是舊戶」就換成舊戶能領的，和舊戶按「投進」的結果一樣。
/** @type {(bank: PageBank) => void} */
function becomeExisting(bank) {
  const putBack = remember(bank);
  setPast(bank.id, true);
  mine[bank.id] = putIn(bank, "existing", TODAY);
  noteUntil(bank);
  const o = chosen(bank);
  const text = o ? `改當舊戶算 ${percent(topRate(o))}%` : noPlan(bank);
  offerUndo(`${bank.account} ${text}`, () => {
    putBack();
    changed($("ranking"));
    $("said").textContent = `已復原，${bank.account} 當新戶算`;
    lookAtCard(bank);
  }, text);
  changed($("ranking"));
  $("said").textContent = `${bank.account} ${text}`;
  lookAtCard(bank);
}

/** @type {(bank: PageBank) => void} */
function takeOut(bank) {
  const place = jarOrder.indexOf(bank.id);
  const putBack = remember(bank);
  delete mine[bank.id];
  offerUndo(`${bank.account} 拿出來了`, () => {
    putBack();
    changed();
    $("said").textContent = `已復原，${bank.account} 在撲滿裡`;
  }, "已拿出");
  changed();
  $("said").textContent = `已從撲滿拿出 ${bank.account}`;
  jars.get(jarOrder[Math.min(place, jarOrder.length - 1)])?.querySelector(".pick:enabled, .calendar:not([hidden]), .start:not([hidden]), .amount input").focus({ preventScroll: true });
}

let undo = null, swap = null, undoTimer = 0;
// 手機的訊息條要放小豬和金額，位置不夠時用 short。toOld 是按「我是舊戶」要做的事，沒有就不出現那個按鈕。
/** @type {(text: string, action: () => void, short?: string, toOld?: (() => void) | null) => void} */
function offerUndo(text, action, short = text, toOld = null) {
  undo = action;
  swap = toOld;
  $("undo-old").hidden = !toOld;
  $("undo-text").textContent = isPigAway() ? short : text;
  $("undo").classList.toggle("with-pig", isPigAway());
  $("undo").hidden = false;
  clearTimeout(undoTimer);
  const close = () => {
    // 正要按的時候不收起來。手機點過的地方會一直算 :hover，所以只看有滑鼠的。
    if ($("undo").matches(hasMouse.matches ? ":hover, :focus-within" : ":focus-within")) undoTimer = setTimeout(close, 2000);
    else $("undo").hidden = true;
  };
  // 要選的時候，多留一點時間看。
  undoTimer = setTimeout(close, toOld ? 8000 : 4000);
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
