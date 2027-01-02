// 排名的卡片。

/* 排名 */
/** @type {Map<string, HTMLLIElement>} */
const cards = new Map();
let expanded = false;

/** @type {(bank: PageBank) => HTMLLIElement} */
function makeCard(bank) {
  const id = `more-${bank.id}`;
  /** @type {HTMLElement} */
  let mark = el("span", "mark", bank.account[0]);
  mark.setAttribute("aria-hidden", "true");
  if (bank.icon) {
    const image = el("img", "mark");
    image.src = `icons/${bank.icon}`;
    image.alt = "";
    mark = image;
  }
  const bankName = bankNameOf(bank);
  const open = el("button", "open", bankName && el("span", "bank-name", `${bankName} `), bank.account);
  open.type = "button";
  open.setAttribute("aria-expanded", "false");
  open.setAttribute("aria-controls", id);
  const more = el("div", "more");
  more.id = id;
  more.hidden = true;
  open.addEventListener("click", () => {
    more.hidden = !more.hidden;
    open.setAttribute("aria-expanded", String(!more.hidden));
    card.fillMore();
  });
  const box = el("input");
  box.type = "checkbox";
  box.setAttribute("aria-label", `把 ${bank.account} 放進撲滿`);
  box.addEventListener("change", () => toggle(bank, box));
  // 還沒投的是黃底的按鈕，寫「投進」；投過的換成小豬和「已投」，底色變淡。只畫圖案會被當成插圖，所以一定要有字。
  const coin = el("label", "coin", box,
    svg("svg", { class: "ask", viewBox: "0 0 24 24", "aria-hidden": "true" }, svg("use", { href: "#gold" })), el("span", "ask", "投進"),
    svg("svg", { class: "kept", viewBox: "0 0 304 226", "aria-hidden": "true" }, svg("use", { href: "#piglet" })), el("span", "kept", "已投"));
  const ticket = el("button", "ticket num", el("span", "about"), el("span", "rate"));
  ticket.type = "button";
  // 按黃券就打開卡片，直接看新戶的條件。
  ticket.addEventListener("click", () => {
    if (more.hidden) open.click();
    const gift = more.querySelector(".gift");
    if (gift) gift.open = true;
  });
  const rankBadge = el("span", "rank num");
  rankBadge.setAttribute("aria-hidden", "true");
  const card = el("li", "bank",
    el("div", "sheet",
      el("div", "main", rankBadge, mark, el("div", "facts", el("h3", "", open), el("p", "about muted num")), el("p", "rate num"), coin),
      more),
    ticket);
  return card;
}

/** @type {(o: PageOffer) => HTMLElement} */
function tierRows(o) {
  const list = el("div", "tiers");
  let from = 0;
  for (const { rate, up_to } of o.tiers) {
    const range = !up_to ? (from ? `超過 ${wan(from)}` : "沒有寫上限") : from ? `${wan(from)}到 ${wan(up_to)}` : `${wan(up_to)}以內`;
    list.append(el("span", "", range), el("strong", "", `${percent(rate)}%`));
    from = up_to;
  }
  return list;
}

// 小豬拖著泳圈：圈裡是建議存的金額；圈分成幾段，長度是那段能存的錢，顏色越深利率越高。
/** @type {(stop: Stop) => SVGElement} */
function stopPicture({ amount, parts }) {
  const x = 72, y = 60;
  const whole = amount % 1e4 === 0;
  const text = number.format(whole ? amount / 1e4 : amount);
  const size = text.length > 4 ? 19 : text.length > 2 ? 26 : 38;
  const arcs = parts.map(({ from, to, tone }) => {
    const length = (to - from) / amount * 100;
    const gap = parts.length > 1 ? Math.min(1.6, length * .3) : 0;
    return svg("circle", { class: `ring ${tone}`, cx: x, cy: y, r: 44, pathLength: 100, transform: `rotate(-90 ${x} ${y})`,
      "stroke-dasharray": `${length - gap} ${100 - length + gap}`, "stroke-dashoffset": -(from / amount * 100 + gap / 2) });
  });
  const word = (attributes, content) => {
    const node = svg("text", attributes);
    node.textContent = content;
    return node;
  };
  const figure = word({ x, y: y + size * .35 - (whole ? 0 : 6), "text-anchor": "middle", "font-size": size }, text);
  const unit = svg("tspan", whole ? { "font-size": 15, dx: 2 } : { "font-size": 14, x, dy: 17 });
  unit.textContent = whole ? "萬" : "元";
  figure.append(unit);
  // 只有一種利率時，卡片右上角已經寫了。
  const rates = parts.length < 2 ? [] : parts.filter(part => part.rate !== null).flatMap(({ rate, tone }, i) => [
    svg("circle", { class: `dot ${tone}`, cx: 146, cy: 24 + i * 21, r: 5.5 }),
    word({ x: 157, y: 29 + i * 21, "font-size": 15 }, `${percent(rate)}%`)]);
  const range = ({ from, to, rate }) => `${from ? `${wan(from)}到 ${wan(to)}` : `前 ${wan(to)}`} ${rate === null ? "牌告利率" : `${percent(rate)}%`}`;
  return svg("svg", { class: "stop num", viewBox: "0 0 300 134", role: "img", "aria-label": `建議存 ${wan(amount)}：${parts.map(range).join("，")}` },
    svg("path", { class: "far", d: "M0 100C50 94 90 94 150 100S250 106 300 100V134H0Z" }),
    svg("path", { class: "rope", d: "M121 82Q158 108 203 92" }),
    svg("g", { class: "bob" }, svg("use", { href: "#piglet", x: 200, y: 63, width: 88, height: 65.4, transform: "rotate(-7 244 104)" })),
    svg("g", { class: "bob" }, svg("circle", { class: "hole", cx: x, cy: y, r: 37 }), ...arcs, figure),
    svg("path", { class: "near", d: "M0 110C50 104 90 104 150 110S250 116 300 110V134H0Z" }),
    svg("path", { class: "ripple", d: "M194 109q8 5 17 2M278 111q9 3 17-2M224 117q18 5 38 0" }), ...rates);
}

// 先寫會影響決定的幾行；完整條件和官網原文按了才展開。
/** @type {(o: PageOffer, folded: boolean, nextRound?: PageOffer, kind?: string) => HTMLElement} */
function offerDetail(o, folded, nextRound, kind = "") {
  /** @returns {[HTMLElement, (name: string, ...content: (Node | string | null)[]) => void]} */
  const rows = () => {
    const table = el("dl", "terms num");
    const add = (name, ...content) => content.some(Boolean) && table.append(el("dt", "", name), el("dd", "", ...content));
    return [table, add];
  };
  // 一件事一行。「以下 5 選 1」是說明，用淡色寫在最前面。
  const lines = tasks => tasks.map(task => el("p", /選 ?\d/.test(task) ? "muted" : "", task));
  const short = iso => shortDate(iso, TODAY);

  const by = joinBy(o);
  const late = by && daysUntil(by, TODAY) < 0;
  const when = isEnded(o, TODAY) ? "已到期"
    : isFuture(o, TODAY) ? [`${short(o.start)} 開始`, by && `${short(by)} 前加入`].filter(Boolean).join("，")
    : by ? [late ? "已截止加入" : `${short(by)} 前加入`, o.end && o.end !== by && !o.period && !o.days && `領到 ${short(o.end)}`].filter(Boolean).join("，")
    : o.end ? `到 ${short(o.end)}` : "官網沒寫到期日";
  const [main, add] = rows();
  const [rest, addRest] = rows();
  const stop = stopAt(o);
  if (stop) addRest("利率", tierRows(o));
  else if (o.tiers.length > 1) add("利率", tierRows(o));
  else add("上限", capOf(o) ? wan(capOf(o)) : "官網沒寫上限");
  add("資格", o.restricted ? el("span", "warn", "限特定身分　") : null, mainRule(o));
  add(nextRound ? "本期" : "期限", when);
  if (nextRound) add("下期", `${short(nextRound.start)} ${joinBy(nextRound) ? `到 ${short(joinBy(nextRound))} 加入` : "開始"}，利率一樣`);
  add("可領", o.period || (o.days ? `${o.days} 天` : null));
  const choice = choiceOf(o.tasks);
  add(choice ? "必做" : needsTask(o) ? "任務" : "步驟", ...lines(choice ? choice.required : mainTasks(o)));
  const choose = choice && el("div", "choose num",
    el("p", "", el("strong", "", `任務 ${choice.title}`), choice.note ? el("span", "muted", choice.note) : null),
    el("ul", "", ...choice.options.map(option => el("li", "", option))));

  addRest("對象", [AUDIENCE[o.audience], o.rule].filter(Boolean).join("，"));
  addRest("活動", o.start || o.end ? `${o.start ? slash(o.start) : ""} 到 ${o.end ? slash(o.end) : "官網沒寫"}` : null);
  addRest("步驟", ...lines(o.tasks));
  addRest("原文", o.quote ? el("q", "", o.quote) : null);
  addRest("出處", `${new URL(o.url).hostname.replace(/^www\./, "")}，${slash(o.checked)} 查閱`);
  const full = el("div", "full", rest);
  full.hidden = true;
  const toggle = el("button", "act fold", "完整條件與原文");
  toggle.type = "button";
  toggle.setAttribute("aria-expanded", "false");
  toggle.addEventListener("click", () => {
    full.hidden = !full.hidden;
    toggle.setAttribute("aria-expanded", String(!full.hidden));
  });
  const site = el("a", "button", "前往官網");
  Object.assign(site, { href: o.url, target: "_blank", rel: "noreferrer" });

  const body = [o.review ? el("p", "warn", "資料待人工確認") : null, o.unclear ? el("p", "warn", `待確認：${o.unclear}`) : null, el("div", "brief", stop ? stopPicture(stop) : null, main), choose, el("div", "from", toggle, site), full];
  if (!folded) return el("div", "offer", ...body);
  // 其他方案先只列名稱和利率。
  const label = o.label || "其他方案";
  return el("details", `offer ${kind}`, el("summary", "fold num", el("span", "", label),
    /%/.test(label) ? null : el("strong", "", headline(o)),
    ...[o.restricted && tagOf("restricted"), needsTask(o) && tagOf("task"), isFuture(o, TODAY) && soonTag(o.start, TODAY)].map(tag => tag ? makeTag(tag) : null)), ...body);
}

/** @type {(o: PageOffer) => (Node | string)[]} */
const rateText = o => [o.tiers.length > 1 ? el("small", "", "最高 ") : "", percent(topRate(o)), el("small", "", "%")];

/** @type {(card: HTMLLIElement, row: Row, place: number) => void} */
function fillCard(card, { bank, old, gift, soon }, place) {
  const owned = Boolean(mine[bank.id]);
  card.classList.toggle("in", owned);
  card.classList.toggle("soon", Boolean(soon));
  const badge = /** @type {HTMLElement} */ (card.querySelector(".rank"));
  badge.textContent = String(place);
  if (place <= 3) badge.dataset.top = String(place);
  else delete badge.dataset.top;
  card.querySelector(".coin input").checked = owned;
  card.querySelector(".coin").title = owned ? "從撲滿拿出來" : "放進撲滿";
  const bankName = bankNameOf(bank);
  const facts = old ? oldFacts(old, soon, TODAY, bank.kept)
    : [gift || viewOf(bank) === "existing" ? "舊戶沒有優惠" : "目前沒有優惠", ...(bank.kept ? [keptTag(bank.kept, TODAY)] : !gift && soon ? [soonTag(soon, TODAY)] : [])];
  // 只有手機寫在這裡，電腦寫在帳戶名稱前面。
  const before = bankName && el("span", "narrow", bankName, typeof facts[0] === "string" ? el("i", "dot", "・") : " ");
  card.querySelector(".sheet .about").replaceChildren(before ?? "", ...showFacts(facts));
  const rate = card.querySelector(".sheet .rate");
  rate.classList.toggle("weak", isWeak(old, LINES.gold));
  rate.replaceChildren(...(old ? rateText(old) : []));

  const ticket = card.querySelector(".ticket");
  if (gift) {
    ticket.querySelector(".about").replaceChildren(...showFacts(giftFacts(gift, soon, TODAY)));
    ticket.querySelector(".rate").replaceChildren(...rateText(gift));
  }
  // 變成舊戶，券就從卡片下面抽走。
  if (!gift && card.classList.contains("gifted") && card.isConnected && !calm.matches) {
    const used = ticket.cloneNode(true);
    used.inert = true;
    card.append(used);
    used.classList.add("used");
    used.animate([{}, { transform: "translateY(34px) rotate(-3deg)", opacity: 0 }], { duration: 450, easing: "ease-in" }).finished.finally(() => used.remove());
  }
  card.classList.toggle("gifted", Boolean(gift));
  ticket.hidden = !gift;

  const group = viewOf(bank) === "new" ? bank.offers : forView(bank, "existing");
  const roundAfter = now => group.find(o => isNextRound(o, now, TODAY));
  const others = group.filter(o => o !== old && o !== gift && !isEnded(o, TODAY) && !group.some(now => roundAfter(now) === o));
  // 打開的卡片才建立內容，其他的先不做，省記憶體和計算。
  const more = card.querySelector(".more");
  card.fillMore = () => more.replaceChildren(...(more.hidden ? [] : [
    ...(old ? [offerDetail(old, false, roundAfter(old))] : []),
    ...(gift ? [offerDetail(gift, Boolean(old), roundAfter(gift), "gift")] : []),
    ...others.map(o => offerDetail(o, true, roundAfter(o)))]));
  card.fillMore();
}

function renderRanking() {
  const few = Object.keys(mine).length <= JAR_TOP;
  const rows = rank(banks, viewOf, TODAY);
  // 沒有要顯示的卡片不建立，按下面的按鈕才做。
  const all = rows.map(row => ({ id: row.bank.id, shown: betterOf(row) }));
  const top = topRows(all, TOP).map(row => row.id);
  const rest = [];
  const shown = rows.flatMap((row, i) => {
    // 自己的帳戶留在畫面上，才能和前幾名比較；有很多家時上面的清單已經列了，不再重複。
    if (!expanded && !top.includes(row.bank.id) && !(few && mine[row.bank.id])) {
      rest.push(all[i]);
      return [];
    }
    if (!cards.has(row.bank.id)) cards.set(row.bank.id, makeCard(row.bank));
    const card = cards.get(row.bank.id);
    fillCard(card, row, i + 1);
    return [card];
  });
  $("ranking").querySelector("ol").replaceChildren(...shown);
  $("more-banks").hidden = !rest.length;
  $("more-banks").textContent = restText(rest);
}
