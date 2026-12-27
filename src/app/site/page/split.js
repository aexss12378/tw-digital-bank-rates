// 分錢：信封和小圖示。

/* 填了總金額就直接給最划算的分法；不想開的按信封拿掉，剩下的重新算。 */
// 和排名一樣先當新戶，除非記得是舊戶，或自己在信封下面改成舊戶。
/** @type {(id: string, back?: string | null) => View} */
const planView = (id, back) => viewOf(byId.get(id)) === "existing" || id !== back && plan.banks.includes(id) && !plan.fresh.includes(id) ? "existing" : "new";
// 已經在領的方案要照原本的算，就算銀行已經不收新的人。
/** @type {(bank: PageBank) => PageOffer | null} */
function heldOffer(bank) {
  const saved = mine[bank.id];
  if (!saved || isGrown(saved, TODAY)) return null;
  const o = savedOffer(bank);
  const fits = o && forView(bank, planView(bank.id)).includes(o);
  return fits && isUsable(o, saved.start, TODAY) ? o : null;
}
// back：假設把這一家加回來，會怎麼分。
/** @type {(back?: string) => Omit<SplitPlan, "earn" | "count"> & { count?: number }} */
function planned(back) {
  const choices = banks.filter(bank => bank.id === back || !plan.skip.includes(bank.id)).map(bank => {
    const view = planView(bank.id, plan.skip.includes(back) ? null : back), held = heldOffer(bank);
    const owned = Boolean(mine[bank.id]) || view === "existing";
    // 還沒有的帳戶，不建議要做任務才拿得到的。
    return { id: bank.id, owned, offers: splitChoices(bank, view, held, TODAY, owned) };
  });
  return bestAnswer(splitPlans(plan.total ?? 0, choices, TODAY)) ?? { puts: {}, left: plan.total ?? 0 };
}
const TILTS = [[0, 0], [2.5, 4], [-3, -5], [3, 7], [-2, -8], [1, 2]];
/** @type {(amount: number) => SVGElement} */
function envelope(amount) {
  const count = noteCount(amount);
  const notes = TILTS.slice(0, count).map(([dx, turn], i) => {
    const note = svg("g", { transform: `translate(${50 + dx} ${32 - 4.6 * i}) rotate(${turn})` },
      svg("rect", { x: -37, width: 74, height: 44, rx: 3, fill: i % 2 || !i ? "#7fb2d3" : "#a5cbe2" }),
      svg("path", { d: "M-34.5 .7H34.5", stroke: "#fff", "stroke-width": 1.4, "stroke-linecap": "round" }));
    if (!i) {
      const sign = svg("text", { y: 20.5, "text-anchor": "middle", "font-size": 13, fill: "#3f7899" });
      sign.textContent = "$";
      note.append(svg("rect", { x: -33, y: 4.5, width: 66, height: 35, rx: 2, fill: "#a5cbe2" }),
        svg("circle", { cy: 16, r: 9, fill: "#d9ebf5" }), sign,
        svg("circle", { cx: -26, cy: 11, r: 2.5, fill: "#d9ebf5" }), svg("circle", { cx: 26, cy: 11, r: 2.5, fill: "#d9ebf5" }));
    }
    return note;
  });
  return svg("svg", { viewBox: "0 0 100 100", "aria-hidden": "true" },
    svg("path", { d: "M6 52 46 23q4-3 8 0l40 29v38H6z", fill: "#e3a916" }),
    svg("g", { class: "notes" }, ...notes.reverse()),
    svg("path", { d: "M6 53q0-3 3-1l37 23q4 2.5 8 0l37-23q3-2 3 1v37q0 6-6 6H12q-6 0-6-6z", fill: "#ffcb2e" }),
    svg("path", { d: "M9 94 40 72M91 94 60 72", stroke: "#efb51c", "stroke-width": 2, "stroke-linecap": "round" }));
}
/** @type {Map<string, HTMLElement>} */
const envelopes = new Map(), spares = new Map();
// 電腦上平常只有右下角的小計算機，按了才打開。
let splitOpen = false;
/** @type {(bank: PageBank, skipped: boolean) => void} */
function setSkipped(bank, skipped) {
  plan.skip = plan.skip.filter(id => id !== bank.id);
  if (skipped) plan.skip.push(bank.id);
  save();
  renderSplit();
  (skipped ? spares.get(bank.id) : envelopes.get(bank.id)?.querySelector(".seal"))?.focus({ preventScroll: true });
  $("said").textContent = `${bank.account} ${skipped ? "拿掉" : "加回來"}了，${$("split-when").textContent} ${$("split-earn").textContent} 元`;
}
/** @type {(bank: PageBank) => HTMLLIElement} */
function makeEnvelope(bank) {
  const seal = el("button", "seal", el("span", "drawing"), token(bank));
  seal.type = "button";
  seal.title = "不要這一家";
  seal.addEventListener("click", () => setSkipped(bank, true));
  const who = el("button", "who-am-i");
  who.type = "button";
  who.addEventListener("click", () => {
    const old = planView(bank.id) === "new";
    for (const key of ["banks", "fresh"]) plan[key] = plan[key].filter(id => id !== bank.id);
    if (old) plan.banks.push(bank.id);
    save();
    renderSplit();
    (envelopes.get(bank.id)?.querySelector(".who-am-i") ?? spares.get(bank.id))?.focus({ preventScroll: true });
  });
  return el("li", "envelope num", seal, el("span", "whose", bank.account), el("b", "put"), el("span", "get"),
    el("p", "tail", who, el("span", "lasts"), el("span", "chore", "任務")));
}
/** @type {(bank: PageBank) => HTMLButtonElement} */
function makeSpare(bank) {
  const button = el("button", "spare", token(bank), el("small", "", bank.account));
  button.type = "button";
  button.addEventListener("click", () => {
    if (!plan.skip.includes(bank.id)) plan.banks = plan.banks.filter(id => id !== bank.id);
    setSkipped(bank, false);
  });
  return button;
}
function renderSplit() {
  const { puts, left, count } = planned();
  // 有要放錢的才有信封。
  const ids = Object.keys(puts).sort((a, b) => puts[b].amount - puts[a].amount);
  const earn = id => monthly(puts[id].offer, puts[id].amount, TODAY);
  $("split").classList.toggle("unfolded", splitOpen);
  $("calc-open").setAttribute("aria-expanded", String(splitOpen));
  $("calc-shows").textContent = plan.total ? number.format(Math.round(plan.total / 1e4)).slice(0, 6) : "0";
  for (const [id, node] of envelopes) if (!ids.includes(id)) { node.remove(); envelopes.delete(id); }
  ids.forEach((id, i) => {
    const bank = byId.get(id);
    if (!envelopes.has(id)) envelopes.set(id, makeEnvelope(bank));
    const node = envelopes.get(id);
    if ($("envelopes").children[i] !== node) $("envelopes").insertBefore(node, $("envelopes").children[i] ?? null);
    const { offer, amount } = puts[id];
    // 張數沒變就不重畫，鈔票才不會一直重新滑進來。
    const count = String(noteCount(amount));
    if (node.dataset.notes !== count) {
      node.dataset.notes = count;
      node.querySelector(".drawing").replaceChildren(envelope(amount));
    }
    const text = wan(amount).replace(/ ([萬億])元$/, "$1").replace(" 元", "元");
    node.querySelector(".put").textContent = text;
    node.querySelector(".get").textContent = `+${number.format(Math.round(earn(id)))}`;
    node.querySelector(".seal").setAttribute("aria-label", `${bank.account} ${text}，按一下不要這一家`);
    node.querySelector(".chore").hidden = !needsTask(offer);
    // 不到 3 個月的寫出領到哪天，到時候要換地方放。
    const held = heldOffer(bank);
    const days = held && mine[id].start ? daysRemaining(held, mine[id].start, TODAY) : lengthOf(offer, TODAY);
    node.querySelector(".lasts").textContent = days < LONG_DAYS ? `到 ${shortDate(lastDay(offer, held && mine[id].start || TODAY), TODAY)}` : "";
    const who = node.querySelector(".who-am-i");
    const view = planView(id);
    // 已經知道是舊戶，或新舊戶都一樣的，不用選。
    who.hidden = viewOf(bank) === "existing" || !bank.offers.some(o => o.audience === "new" && isJoinable(o, TODAY));
    who.textContent = AUDIENCE[view];
    who.setAttribute("aria-label", `${bank.account} 現在當${AUDIENCE[view]}算，改成${AUDIENCE[view === "new" ? "existing" : "new"]}`);
  });
  // 拿掉的，和改成舊戶後沒分到錢的，縮成小圖示，按一下就還原；加回來也分不到錢的不顯示。
  const gone = [...plan.skip, ...plan.banks.filter(id => !puts[id] && !plan.skip.includes(id) && planView(id) === "existing" && viewOf(byId.get(id)) === "new")];
  const unused = plan.total ? gone.filter(id => planned(id).puts[id]) : [];
  for (const [id, node] of spares) if (!unused.includes(id)) { node.remove(); spares.delete(id); }
  for (const id of unused) {
    if (!spares.has(id)) spares.set(id, makeSpare(byId.get(id)));
    const button = spares.get(id);
    const skipped = plan.skip.includes(id);
    button.setAttribute("aria-label", skipped ? `把 ${byId.get(id).account} 加回來` : `${byId.get(id).account} 現在當舊戶算，改成新戶`);
    $("spares").append(button);
  }
  $("envelopes").hidden = !ids.length;
  $("spares").hidden = !unused.length;
  $("split-hint").textContent = !plan.total ? "填總金額，直接告訴你怎麼放" : unused.length ? unused.some(id => plan.skip.includes(id)) ? "拿掉的，按一下加回來" : "舊戶分不到錢，按一下改回新戶" : ids.length ? "不想開的，按信封拿掉" : "";
  $("split-earn").textContent = plan.total > 0 ? number.format(Math.round(ids.reduce((sum, id) => sum + earn(id), 0))) : "—";
  // 有不到 3 個月就結束的，之後會變少，不能寫成每個月都有。
  $("split-when").textContent = ids.some(id => lengthOf(puts[id].offer, TODAY) < LONG_DAYS) ? "第一個月約領" : "每月約領";
  $("split-homes").textContent = !ids.length ? "" : count ? `開 ${count} 家` : "不用開戶";
  $("split-left").textContent = plan.total > 0 && left > 0 ? `還有 ${wan(left)}沒有優惠可以放` : "";
  const used = Object.keys(puts);
  const same = used.length === Object.keys(mine).length && used.every(id => mine[id] && jarOf(byId.get(id)).amount === puts[id].amount && mine[id].offer === puts[id].offer.id);
  $("split-apply").hidden = !used.length || same;
}
// 照信封的分法換掉小豬裡的帳戶。
function applySplit() {
  const { puts } = planned();
  const before = JSON.stringify({ mine, past });
  const order = jarOrder;
  const next = {};
  for (const [id, { offer, amount }] of Object.entries(puts)) {
    const start = mine[id]?.offer === offer.id && mine[id].start || (offer.days ? TODAY : null);
    next[id] = { view: planView(id), offer: offer.id, amount, start };
  }
  mine = next;
  for (const id of Object.keys(mine)) {
    if (mine[id].view === "existing") setPast(id, true);
    noteUntil(byId.get(id));
  }
  jarOrder = careFirst(Object.keys(mine).map(id => jarOf(byId.get(id))), WARN_DAYS).map(x => x.bank.id);
  splitOpen = false;
  // 手機上直接帶去看小豬。
  if (phone.matches) setTab("mine");
  offerUndo(`${jarOrder.length} 家放進小豬了`, () => {
    ({ mine, past } = JSON.parse(before));
    jarOrder = order;
    changed($("ranking"));
    $("said").textContent = "已復原";
  });
  changed($("ranking"));
  $("said").textContent = `${jarOrder.length} 家放進小豬了`;
}
