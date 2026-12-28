// 分錢：先放進已經有的帳戶，要不要多開由使用者自己加。

/* 開戶要花時間，開了還要管，所以不直接叫人開；每一家寫出多開它能多領多少，按一下才加入。 */
// 和排名一樣先當新戶，除非記得是舊戶，或自己說已經有了。
/** @type {(id: string) => View} */
const planView = id => viewOf(byId.get(id)) === "existing" || plan.banks.includes(id) && !plan.fresh.includes(id) ? "existing" : "new";
// 不用再開戶的：小豬裡的、以前開過的、自己在這裡加的。
/** @type {(bank: PageBank) => boolean} */
const isOwned = bank => Boolean(mine[bank.id]) || viewOf(bank) === "existing" || plan.banks.includes(bank.id);
// 這次要放錢的：有的帳戶，加上自己決定要開的。
/** @type {(bank: PageBank) => boolean} */
const isUsed = bank => isOwned(bank) ? !plan.skip.includes(bank.id) : plan.open.includes(bank.id);
// 已經在領的方案要照原本的算，就算銀行已經不收新的人。
/** @type {(bank: PageBank) => PageOffer | null} */
function heldOffer(bank) {
  const saved = mine[bank.id];
  if (!saved || isGrown(saved, TODAY)) return null;
  const o = savedOffer(bank);
  const fits = o && forView(bank, planView(bank.id)).includes(o);
  return fits && isUsable(o, saved.start, TODAY) ? o : null;
}
/** @type {(bank: PageBank) => Choice} */
function asChoice(bank) {
  const owned = isOwned(bank);
  // 還沒有的帳戶，不建議要做任務才拿得到的。
  return { id: bank.id, owned, offers: splitChoices(bank, planView(bank.id), heldOffer(bank), TODAY, owned) };
}
/** @type {(used?: PageBank[]) => Split} */
function planned(used = banks.filter(isUsed)) {
  const { puts, left } = splitMoney(plan.total ?? 0, used.map(asChoice), TODAY);
  return { puts, left, earn: earnOf(puts, TODAY) };
}
// 還沒有的帳戶，多開這一家能多領多少。已經加入的放最前面，算的是少了它會少領多少。
/** @type {(now: Split) => { bank: PageBank; added: boolean; gain: number; put: Puts[string] | undefined }[]} */
function extrasFor({ puts, earn }) {
  const used = banks.filter(isUsed);
  return banks.filter(bank => !isOwned(bank)).map(bank => {
    const added = isUsed(bank);
    const other = planned(added ? used.filter(x => x !== bank) : [...used, bank]);
    return { bank, added, gain: Math.abs(other.earn - earn), put: (added ? puts : other.puts)[bank.id] };
  }).filter(x => x.added || x.put && x.gain >= 1).sort((a, b) => +b.added - +a.added || b.gain - a.gain);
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
const envelopes = new Map(), haves = new Map(), spares = new Map(), extras = new Map();
// 電腦上平常只有右下角的小計算機，按了才打開。
let splitOpen = false;
// picking：正在挑自己有哪些帳戶；allExtras：可以多開的全部列出來。
let picking = false, allExtras = false;
const EXTRA_TOP = 3;
const without = (list, id) => list.filter(item => item !== id);
// 上面的信封變多變少時，剛按的東西留在手指下面，不會跑掉。
/** @type {(node: HTMLElement, name: string, act: () => void) => void} */
function choose(node, name, act) {
  const before = node.getBoundingClientRect().top;
  act();
  save();
  renderSplit();
  if (node.isConnected) {
    node.focus({ preventScroll: true });
    const by = node.getBoundingClientRect().top - before;
    (phone.matches ? window : $("split")).scrollBy({ top: by, behavior: "instant" });
  }
  $("said").textContent = `${name}，${$("split-when").textContent} ${$("split-earn").textContent} 元`;
}
/** @type {(bank: PageBank) => string} */
const fullName = bank => [bankNameOf(bank), bank.account].filter(Boolean).join(" ");
/** @type {(bank: PageBank) => HTMLLIElement} */
function makeEnvelope(bank) {
  const who = el("button", "who-am-i");
  who.type = "button";
  who.addEventListener("click", () => {
    const old = planView(bank.id) === "new";
    choose(who, `${bank.account} 改成${AUDIENCE[old ? "existing" : "new"]}`, () => {
      plan.fresh = without(plan.fresh, bank.id);
      if (!old) plan.fresh.push(bank.id);
      if (!plan.banks.includes(bank.id)) plan.banks.push(bank.id);
    });
  });
  return el("li", "envelope num", el("div", "seal", el("span", "drawing"), token(bank)), el("span", "whose", bank.account), el("b", "put"), el("span", "get"),
    el("p", "tail", who, el("span", "opening", "要開戶"), el("span", "lasts"), el("span", "chore", makeTag(tagOf("task")))));
}
// 已經有的帳戶：打勾的會放錢，再按一次這次就不放。
/** @type {(bank: PageBank) => HTMLButtonElement} */
function makeHave(bank) {
  const button = el("button", "have", token(bank), el("span", "", bank.account));
  button.type = "button";
  button.addEventListener("click", () => {
    const used = isUsed(bank);
    choose(button, `${bank.account} ${used ? "不放了" : "加入了"}`, () => {
      plan.skip = without(plan.skip, bank.id);
      if (!used) return;
      // 只在這裡加過的，直接拿掉；小豬裡的和以前開過的，只有這次不放。
      if (mine[bank.id] || viewOf(bank) === "existing") plan.skip.push(bank.id);
      else for (const key of ["banks", "fresh"]) plan[key] = without(plan[key], bank.id);
    });
  });
  return button;
}
/** @type {(bank: PageBank) => HTMLButtonElement} */
function makeSpare(bank) {
  const bankName = bankNameOf(bank);
  const button = el("button", "spare", token(bank), bankName && el("small", "muted", bankName), el("small", "", bank.account));
  button.type = "button";
  button.setAttribute("aria-label", `我有 ${fullName(bank)}`);
  button.addEventListener("click", () => {
    choose($("split-pick"), `${bank.account} 加入了`, () => {
      plan.open = without(plan.open, bank.id);
      plan.banks.push(bank.id);
    });
  });
  return button;
}
/** @type {(bank: PageBank) => HTMLLIElement} */
function makeExtra(bank) {
  const button = el("button", "extra", token(bank), el("span", "words", el("b", "", fullName(bank)), el("small", "muted")), el("span", "gain money"), el("span", "tick"));
  button.type = "button";
  button.addEventListener("click", () => {
    const added = isUsed(bank);
    choose(button, `${bank.account} ${added ? "不開了" : "加入了"}`, () => {
      plan.open = without(plan.open, bank.id);
      if (!added) plan.open.push(bank.id);
    });
  });
  return el("li", "", button);
}
// 照順序排好；不在清單裡的拿掉。已經在畫面上的沿用，焦點和動畫才不會斷。
/** @type {(box: HTMLElement, nodes: Map<string, HTMLElement>, list: PageBank[], make: (bank: PageBank) => HTMLElement) => void} */
function arrange(box, nodes, list, make) {
  const ids = list.map(bank => bank.id);
  for (const [id, node] of nodes) if (!ids.includes(id)) { node.remove(); nodes.delete(id); }
  list.forEach((bank, i) => {
    if (!nodes.has(bank.id)) nodes.set(bank.id, make(bank));
    const node = nodes.get(bank.id);
    if (box.children[i] !== node) box.insertBefore(node, box.children[i] ?? null);
  });
  box.hidden = !list.length;
}
const shortWan = amount => wan(amount).replace(/ ([萬億])元$/, "$1").replace(" 元", "元");
// 不到 3 個月的寫出領到哪天，到時候要換地方放。
/** @type {(bank: PageBank, offer: PageOffer) => string} */
function untilText(bank, offer) {
  const held = heldOffer(bank), start = mine[bank.id]?.start;
  const days = held && start ? daysRemaining(held, start, TODAY) : lengthOf(offer, TODAY);
  return days < LONG_DAYS ? `到 ${shortDate(lastDay(offer, held && start || TODAY), TODAY)}` : "";
}
// 還有新戶優惠可以加入的，才分得出新戶和舊戶。
/** @type {(bank: PageBank) => boolean} */
const canBeNew = bank => isOwned(bank) && viewOf(bank) !== "existing" && bank.offers.some(o => o.audience === "new" && isJoinable(o, TODAY));
function renderSplit() {
  plan.open = plan.open.filter(id => !isOwned(byId.get(id)));
  const now = planned(), { puts, left, earn } = now;
  $("split").classList.toggle("unfolded", splitOpen);
  $("calc-open").setAttribute("aria-expanded", String(splitOpen));
  $("calc-shows").textContent = plan.total ? number.format(Math.round(plan.total / 1e4)).slice(0, 6) : "0";

  const owned = banks.filter(isOwned);
  arrange($("split-haves"), haves, owned, makeHave);
  for (const bank of owned) haves.get(bank.id).setAttribute("aria-pressed", String(isUsed(bank)));
  $("split-pick").textContent = picking ? "選好了" : owned.length ? "＋ 還有別家" : "＋ 選我有的帳戶";
  $("split-pick").setAttribute("aria-expanded", String(picking));
  arrange($("spares"), spares, picking ? banks.filter(bank => !isOwned(bank)) : [], makeSpare);

  // 有要放錢的才有信封。當成舊戶就分不到錢的也留著，才能改回新戶。
  const amountOf = bank => puts[bank.id]?.amount ?? 0;
  const shown = banks.filter(bank => puts[bank.id] || plan.total && isUsed(bank) && canBeNew(bank) && planView(bank.id) === "existing")
    .sort((a, b) => amountOf(b) - amountOf(a));
  arrange($("envelopes"), envelopes, shown, makeEnvelope);
  for (const bank of shown) {
    const node = envelopes.get(bank.id), put = puts[bank.id];
    // 張數沒變就不重畫，鈔票才不會一直重新滑進來。
    const count = String(noteCount(amountOf(bank)));
    if (node.dataset.notes !== count) {
      node.dataset.notes = count;
      node.querySelector(".drawing").replaceChildren(envelope(amountOf(bank)));
    }
    node.querySelector(".put").textContent = put ? shortWan(put.amount) : "沒分到";
    node.querySelector(".get").textContent = put ? `+${number.format(Math.round(monthly(put.offer, put.amount, TODAY)))}` : "";
    node.querySelector(".chore").hidden = !put || !needsTask(put.offer);
    const until = put && untilText(bank, put.offer);
    node.querySelector(".lasts").replaceChildren(...(until ? [makeTag(tagOf("ends", until))] : []));
    node.querySelector(".opening").hidden = isOwned(bank);
    const who = node.querySelector(".who-am-i"), view = planView(bank.id);
    who.hidden = !canBeNew(bank);
    who.replaceChildren(makeTag(tagOf(view)));
    who.setAttribute("aria-label", `${bank.account} 現在當${AUDIENCE[view]}算，改成${AUDIENCE[view === "new" ? "existing" : "new"]}`);
  }
  const used = Object.keys(puts), opens = used.filter(id => plan.open.includes(id)).length;
  $("split-line").hidden = !used.length;
  $("split-earn").textContent = used.length ? number.format(Math.round(earn)) : "—";
  // 有不到 3 個月就結束的，之後會變少，不能寫成每個月都有。
  $("split-when").textContent = used.some(id => lengthOf(puts[id].offer, TODAY) < LONG_DAYS) ? "第一個月約領" : "每月約領";
  $("split-homes").textContent = !used.length ? "" : opens ? `要開 ${opens} 家` : "不用開戶";
  $("split-left").textContent = used.length && left > 0 ? `還有 ${wan(left)}沒有優惠可以放` : "";
  $("split-hint").textContent = !plan.total ? "填總金額，先放進你有的帳戶" : used.length ? "" : owned.some(isUsed) ? "你有的帳戶現在沒有優惠" : "選你有的帳戶，或從下面挑一家開";
  const same = used.length === Object.keys(mine).length && used.every(id => mine[id] && jarOf(byId.get(id)).amount === puts[id].amount && mine[id].offer === puts[id].offer.id);
  $("split-apply").hidden = !used.length || same;

  const all = plan.total ? extrasFor(now) : [];
  const listed = all.filter((x, i) => allExtras || x.added || i < EXTRA_TOP + plan.open.length);
  arrange($("split-extras"), extras, listed.map(x => x.bank), makeExtra);
  for (const { bank, added, gain, put } of listed) {
    const node = extras.get(bank.id);
    node.querySelector(".extra").setAttribute("aria-pressed", String(added));
    const until = put && untilText(bank, put.offer);
    node.querySelector("small").replaceChildren(...showFacts(!put ? ["分不到錢，可以不用開"]
      : [`放 ${shortWan(put.amount)}`, headline(put.offer), until && tagOf("ends", until)].filter(isFact)));
    node.querySelector(".gain").textContent = `+${number.format(Math.round(gain))}`;
  }
  $("split-more").hidden = !all.length;
  $("split-more-title").textContent = `${used.length ? "再開一家，第一個月多領" : "開一家，第一個月可以領"}`;
  $("split-more-all").hidden = listed.length === all.length;
  $("split-more-all").textContent = `再看 ${all.length - listed.length} 家`;
  // 想一次開好幾家的人，直接給最少家數、領到差不多最多的那一組。
  const best = all.length ? bestAnswer(splitPlans(plan.total, banks.filter(bank => !plan.skip.includes(bank.id)).map(asChoice), TODAY)) : null;
  const group = $("split-group");
  group.ids = Object.keys(best?.puts ?? {}).filter(id => !isOwned(byId.get(id)));
  group.hidden = group.ids.length < 2 || best.earn < earn + 1;
  group.textContent = group.hidden ? "" : `一次開 ${group.ids.length} 家，第一個月約領 ${number.format(Math.round(best.earn))} 元`;
}
// 照信封的分法換掉小豬裡的帳戶。
function applySplit() {
  const { puts } = planned();
  const { banks: had, fresh, open } = plan;
  const before = JSON.stringify({ mine, past, plan: { banks: had, fresh, open } });
  const order = jarOrder;
  const next = {};
  for (const [id, { offer, amount }] of Object.entries(puts)) {
    const start = mine[id]?.offer === offer.id && mine[id].start || (offer.days ? TODAY : null);
    next[id] = { view: planView(id), offer: offer.id, amount, start };
  }
  // 這次沒放錢的帳戶還是自己的，下次分錢時不用再說一次。
  for (const [id, { view }] of Object.entries(mine)) if (!next[id]) {
    if (!plan.banks.includes(id)) plan.banks = [...plan.banks, id];
    if (view === "new" && !plan.fresh.includes(id)) plan.fresh = [...plan.fresh, id];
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
    const old = JSON.parse(before);
    ({ mine, past } = old);
    Object.assign(plan, old.plan);
    jarOrder = order;
    changed($("ranking"));
    $("said").textContent = "已復原";
  });
  changed($("ranking"));
  $("said").textContent = `${jarOrder.length} 家放進小豬了`;
}
