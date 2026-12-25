const $ = id => document.getElementById(id);
const TOP = 10;
const WARN_DAYS = 30;
const COLORS = ["#ffb01f", "#3fa565", "#ff9d5c", "#a9d267", "#1f7f78", "#ffe58a", "#e8806a", "#8fcfb4"];
// 小窗的上下緣，以及豬背投幣孔的中心（都是小豬圖裡的座標）。
const BELLY = { top: 70, bottom: 190, x: 136 };
const SLOT = { x: 136, y: 40 };
// 硬幣拋到投幣孔、再落到錢面的時間，合起來要等於 CSS 的 --land。
const TOSS = 550, FALL = 320;

const now = new Date();
const TODAY = [now.getFullYear(), now.getMonth() + 1, now.getDate()].map(n => String(n).padStart(2, "0")).join("-");
const banks = JSON.parse($("data").textContent);
const byId = new Map(banks.map(b => [b.id, b]));
const calm = matchMedia("(prefers-reduced-motion: reduce)");

const format = new Intl.NumberFormat("zh-TW", { maximumFractionDigits: 2 });
const wan = amount => amount >= 10000 ? `${format.format(amount / 10000)} 萬元` : `${format.format(amount)} 元`;
const yuan = amount => `${format.format(Math.round(amount))} 元`;
const slash = iso => iso.replaceAll("-", "/");
const percent = rate => rate.toFixed(3).replace(/0$/, "");
const headline = o => `${o.tiers.length > 1 ? "最高 " : ""}${percent(topRate(o))}%`;
const AUDIENCE = { new: "新戶", existing: "舊戶", all: "新舊戶皆可", unclear: "適用對象待確認" };

function el(tag, className = "", ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children.filter(child => child !== null));
  return node;
}
const SVG = "http://www.w3.org/2000/svg";
function svg(tag, attributes, ...children) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

// mine：投進小豬的帳戶，例如 {richart: {view, amount, offer, start, color}}。
// amount 是 null 代表存滿；offer 是選定的方案；start 是有天數限制的優惠開始領的日子。
let mine = {};
try { mine = JSON.parse(localStorage.getItem("jars")) || {}; } catch {}
const save = () => { try { localStorage.setItem("jars", JSON.stringify(mine)); } catch {} };
const viewOf = bank => mine[bank.id]?.view === "existing" ? "existing" : "new";
const freeColor = () => {
  const used = Object.values(mine).map(m => m.color);
  const free = COLORS.findIndex((_, i) => !used.includes(i));
  return free < 0 ? used.length % COLORS.length : free;
};
// 銀行下架後移除之前存下的帳戶；舊格式沒有顏色，補上。
for (const id of Object.keys(mine)) {
  if (!byId.has(id)) delete mine[id];
  else mine[id].color ??= freeColor();
}

function chosen(bank) {
  const saved = mine[bank.id];
  return bank.offers.find(o => o.id === saved.offer)
    ?? bestLong(bank, viewOf(bank), TODAY) ?? bestShort(bank, viewOf(bank), TODAY);
}
// 這一家現在的狀況；usable 是 false 代表已經領不到。
function jarOf(bank) {
  const saved = mine[bank.id];
  const o = chosen(bank);
  const usable = Boolean(o) && isUsable(o, saved.start, TODAY);
  const amount = saved.amount ?? (o ? usualAmount(o) : 0);
  const cap = o && capOf(o);
  return {
    bank, o, usable, amount, cap,
    earn: usable ? monthly(o, amount, TODAY) : 0,
    goal: cap && cap <= BIG_CAP ? cap : amount,
    left: o ? daysRemaining(o, saved.start, TODAY) : null,
  };
}

function token(bank) {
  const node = el("span", "token");
  if (bank.icon) {
    const image = el("img");
    image.src = `icons/${bank.icon}`;
    image.alt = "";
    node.append(image);
  } else node.append(bank.account[0]);
  node.setAttribute("aria-hidden", "true");
  return node;
}
const paint = (node, bank) => node.style.setProperty("--color", COLORS[mine[bank.id].color]);

const nextStart = offers => offers.filter(o => isFuture(o, TODAY)).map(o => o.start).sort()[0];
const startText = iso => `${slash(iso).slice(5)} 開始`;

/* 排名 */
const cards = new Map();
const expanded = { long: false, short: false };

// 還沒投的硬幣：一枚金幣懸在投幣孔上方，和小豬背上的圖一樣。
function insertCoin() {
  return svg("svg", { viewBox: "0 0 36 36", "aria-hidden": "true" },
    svg("g", { class: "drop" }, svg("use", { href: "#gold", x: 6, y: 0, width: 24, height: 24 })),
    svg("rect", { x: 5, y: 28, width: 26, height: 4.5, rx: 2.25, fill: "#b85656" }));
}

function makeCard(zone, bank) {
  const id = `more-${zone}-${bank.id}`;
  let mark = el("span", "mark", bank.account[0]);
  mark.setAttribute("aria-hidden", "true");
  if (bank.icon) {
    mark = el("img", "mark");
    mark.src = `icons/${bank.icon}`;
    mark.alt = "";
  }
  const open = el("button", "open", bank.account.includes(bank.name) ? null : el("span", "bank-name", `${bank.name} `), bank.account);
  open.type = "button";
  open.setAttribute("aria-expanded", "false");
  open.setAttribute("aria-controls", id);
  const more = el("div", "more");
  more.id = id;
  more.hidden = true;
  open.addEventListener("click", () => {
    more.hidden = !more.hidden;
    open.setAttribute("aria-expanded", String(!more.hidden));
  });
  const box = el("input");
  box.type = "checkbox";
  box.setAttribute("aria-label", `把 ${bank.account} 放進撲滿`);
  box.addEventListener("change", () => toggle(bank, box));
  const coin = el("label", "coin", box, insertCoin(), token(bank));
  coin.title = "放進撲滿";
  return el("li", "bank",
    el("div", "main", el("p", "place num"), mark, el("div", "name", el("h3", "", open), el("p")), el("div", "view num"), coin),
    more);
}

function tierRows(o) {
  const list = el("dl", "tiers num");
  let from = 0;
  for (const { rate, up_to } of o.tiers) {
    const range = !up_to ? (from ? `超過 ${wan(from)}` : "沒有寫上限") : from ? `${wan(from)}到 ${wan(up_to)}` : `${wan(up_to)}以內`;
    list.append(el("dt", "", range), el("dd", "", `${percent(rate)}%`));
    from = up_to;
  }
  return list;
}

function offerDetail(o, showTitle) {
  const box = el("div", "offer");
  if (showTitle) box.append(el("h4", "num", `${o.label || "其他方案"} ${headline(o)}`));
  if (o.review) box.append(el("p", "warn", "資料待人工確認"));
  const date = isEnded(o, TODAY) ? "已到期" : isFuture(o, TODAY) ? `${slash(o.start)} 開始`
    : joinBy(o) === o.end && o.end ? `${slash(o.end)} 前加入` : o.end ? `活動到 ${slash(o.end)}` : "到期日未標示";
  if (o.restricted) box.append(el("p", "warn", "限特定身分"));
  if (o.join_by && o.join_by !== o.end && !isEnded(o, TODAY)) {
    box.append(el("p", "num", daysUntil(o.join_by, TODAY) < 0 ? "已截止加入" : `最晚 ${slash(o.join_by)} 加入`));
  }
  box.append(el("p", "num", [date, AUDIENCE[o.audience], o.rule].filter(Boolean).join("・")), tierRows(o));
  if (o.period || o.days) box.append(el("p", "muted num", `可領：${o.period || `${o.days} 天`}`));
  if (o.tasks.length) box.append(el("ul", "", ...o.tasks.map(task => el("li", "", task))));
  return box;
}

function fillCard(card, zone, { bank, offer, total }, place) {
  const view = viewOf(bank);
  const group = forView(bank, view);
  const owned = Boolean(mine[bank.id]);
  card.classList.toggle("in", owned);
  card.querySelector(".coin input").checked = owned;
  if (owned) paint(card.querySelector(".token"), bank);
  card.querySelector(".place").textContent = offer ? place : "–";

  const info = card.querySelector(".name p");
  info.className = `num ${offer?.review || offer?.audience === "unclear" ? "warn" : "muted"}`;
  info.textContent = !offer ? "" : offer.review ? "待人工確認"
    : [AUDIENCE[offer.audience], joinBy(offer) ? `${slash(joinBy(offer))} 前加入` : offer.end && `到 ${slash(offer.end)}`].filter(Boolean).join("・");

  if (offer) {
    const cap = capOf(offer);
    const many = offer.tiers.length > 1;
    card.querySelector(".view").replaceChildren(
      el("p", "rate", many ? el("small", "", "最高 ") : null, percent(topRate(offer)), el("small", "", "%")),
      zone === "short"
        ? el("p", "gain", el("small", "", `${offer.days ? "" : "剩 "}${lengthOf(offer, TODAY)} 天`), `共 ${yuan(total)}`)
        : el("p", "gain", `約 ${yuan(total)}`, el("small", "cap", cap ? `上限 ${wan(cap)}` : many ? "分段計息" : "沒有寫上限")));
  } else {
    const next = nextStart(group);
    const why = next ? startText(next) : group.length ? "已到期" : `沒有${view === "new" ? "新戶" : "舊戶"}優惠`;
    card.querySelector(".view").replaceChildren(el("p", "none", why));
  }

  // 每個方案只寫在自己那一區；還沒開始的寫在第一區，這家不在第一區時才寫在短期。
  const inLong = Boolean(bestLong(bank, view, TODAY));
  const others = group.filter(o => o !== offer && !isEnded(o, TODAY)
    && (isFuture(o, TODAY) ? inLong === (zone === "long") || !offer : isLong(o, TODAY) === (zone === "long")));
  const link = el("a", "button", "前往官網");
  link.href = (offer ?? others[0] ?? bank.offers[0]).url;
  link.target = "_blank";
  link.rel = "noreferrer";
  card.querySelector(".more").replaceChildren(
    ...(offer ? [offerDetail(offer, false)] : []), ...others.map(o => offerDetail(o, true)), link);
}

function renderRanking() {
  for (const [zone, rows] of Object.entries(rank(banks, viewOf, TODAY))) {
    const section = $(zone);
    const list = section.querySelector("ol");
    section.hidden = !rows.length;
    const shown = rows.map((row, i) => {
      const key = `${zone}:${row.bank.id}`;
      if (!cards.has(key)) cards.set(key, makeCard(zone, row.bank));
      const card = cards.get(key);
      fillCard(card, zone, row, i + 1);
      // 自己的帳戶一定留在畫面上，才能和前幾名比較。
      card.hidden = !expanded[zone] && i >= TOP && !mine[row.bank.id];
      return card;
    });
    list.replaceChildren(...shown);
    const all = section.querySelector(".show-all");
    all.hidden = expanded[zone] || rows.length <= TOP;
    all.textContent = `顯示全部 ${rows.length} 家`;
  }
}

/* 小豬 */
let surface = BELLY.bottom;
const layers = new Map();
const jars = new Map();

function makeLayer(bank) {
  const color = COLORS[mine[bank.id].color];
  // 每 80 單位一個波，往左移一個波長剛好接回原樣。
  const badge = svg("g", { class: "badge" }, svg("circle", { r: 11, fill: "#fff" }),
    bank.icon ? svg("image", { href: `icons/${bank.icon}`, x: -7, y: -7, width: 14, height: 14 })
      : svg("text", { "text-anchor": "middle", y: 4.5, "font-size": 13, "font-weight": 700 }, bank.account[0]));
  const layer = svg("g", { class: "layer" }, svg("title", {}),
    svg("path", { class: "wave", d: `M0 0${"q20-7 40 0t40 0".repeat(5)}V240H0Z`, fill: color }), badge);
  layer.style.transform = `translateY(${BELLY.bottom + 8}px)`;
  layer.addEventListener("click", () => openJar(bank));
  return layer;
}

function openJar(bank) {
  const details = jars.get(bank.id).querySelector("details");
  details.open = true;
  details.querySelector("summary").focus({ preventScroll: true });
  details.scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" });
}

function renderPig(owned) {
  const filled = owned.filter(x => x.amount > 0);
  const deposited = filled.reduce((sum, x) => sum + x.amount, 0);
  const goal = owned.reduce((sum, x) => sum + Math.max(x.goal, x.amount), 0);
  const share = goal ? deposited / goal : 0;
  // 存滿時也在豬背下留一點空，看得到最上面的錢面。
  const height = (BELLY.bottom - BELLY.top - 16) * share;
  const thin = Math.min(8, height / (filled.length || 1));
  const spare = height - thin * filled.length;
  let y = BELLY.bottom;
  const order = [];
  for (const { bank, amount } of filled) {
    if (!layers.has(bank.id)) layers.set(bank.id, makeLayer(bank));
    const layer = layers.get(bank.id);
    const thick = thin + spare * amount / deposited;
    y -= thick;
    layer.querySelector("title").textContent = `${bank.account} ${wan(amount)}`;
    const badge = layer.querySelector(".badge");
    badge.setAttribute("transform", `translate(${BELLY.x} ${thick / 2 + 2})`);
    badge.setAttribute("visibility", thick >= 25 ? "visible" : "hidden");
    order.unshift([layer, y]);
  }
  for (const [id, layer] of layers) {
    if (!filled.some(x => x.bank.id === id)) { layer.remove(); layers.delete(id); }
  }
  // 上層先畫、下層後畫，所以每層只要移動上緣。位置沒變的不重新插入，動畫才會接續。
  order.forEach(([layer], i) => {
    if ($("layers").children[i] !== layer) $("layers").insertBefore(layer, $("layers").children[i] ?? null);
  });
  surface = y;
  $("layers").getBoundingClientRect();
  order.forEach(([layer, top]) => { layer.style.transform = `translateY(${top}px)`; });
  $("pig").classList.toggle("empty", !owned.length);
  $("pig").setAttribute("aria-label", !filled.length ? "空的小豬撲滿"
    : `小豬撲滿，存了 ${Math.round(share * 100)}%：${filled.map(x => `${x.bank.account} ${wan(x.amount)}`).join("、")}`);
}

function makeJar(bank) {
  const amount = el("input");
  Object.assign(amount, { type: "number", min: 0, step: "any", inputMode: "decimal" });
  amount.setAttribute("aria-label", `${bank.account} 存了多少萬元`);
  amount.addEventListener("input", () => {
    mine[bank.id].amount = amount.value === "" ? null : Math.max(0, Math.round(amount.valueAsNumber * 10000));
    save();
    renderJars();
  });
  // 改完金額，存得比原本多時也投一枚硬幣。
  let before = 0;
  amount.addEventListener("focus", () => { before = amount.valueAsNumber || 0; });
  amount.addEventListener("change", () => {
    if (amount.valueAsNumber > before) saveCoin(bank, coin.getBoundingClientRect());
    before = amount.valueAsNumber || 0;
  });
  const plan = el("select");
  plan.setAttribute("aria-label", `${bank.account} 適用的方案`);
  plan.addEventListener("change", () => {
    const o = bank.offers.find(item => item.id === plan.value);
    mine[bank.id] = { view: o?.audience === "new" ? "new" : "existing", offer: o?.id, amount: null, color: mine[bank.id].color };
    amount.value = "";
    changed();
  });
  const start = el("input");
  Object.assign(start, { type: "date", max: TODAY });
  start.addEventListener("change", () => {
    mine[bank.id].start = start.value || null;
    save();
    renderJars();
  });
  const calendar = el("a", "calendar", "到期提醒");
  calendar.download = "";
  calendar.setAttribute("aria-label", `把 ${bank.account} 到期日加到行事曆`);
  const coin = token(bank);
  paint(coin, bank);
  return el("li", "jar", el("details", "",
    el("summary", "", coin, el("span", "who num"), el("span", "days num"), el("span", "earn num")),
    el("div", "edit",
      el("label", "num", "存了 ", amount, " 萬元"),
      el("label", "plan", "方案 ", plan),
      el("label", "start", "開始日 ", start),
      el("span", "muted num capacity"), calendar)));
}

function renderJars() {
  const owned = Object.keys(mine).map(id => jarOf(byId.get(id)));
  $("jars").hidden = !owned.length;
  for (const [id, jar] of jars) if (!mine[id]) { jar.remove(); jars.delete(id); }
  for (const { bank, o, usable, amount, cap, earn, left } of owned) {
    if (!jars.has(bank.id)) {
      jars.set(bank.id, makeJar(bank));
      $("jar-list").append(jars.get(bank.id));
    }
    const find = selector => jars.get(bank.id).querySelector(selector);
    find(".who").replaceChildren(bank.account, el("span", "jar-rate", usable ? ` ${headline(o)}` : ""));
    find(".earn").textContent = yuan(earn);

    const over = cap ? amount - cap : 0;
    const next = nextStart(forView(bank, viewOf(bank)));
    find(".days").textContent = !o ? (next ? startText(next) : "沒有舊戶優惠")
      : !usable ? "已到期，該換了"
      : over > 0 ? `多存了 ${wan(over)}`
      : left === null ? (o.days ? `可領 ${o.days} 天` : "") : left === 0 ? "今天到期" : `剩 ${left} 天`;
    const warn = !usable || over > 0 || (left !== null && left <= WARN_DAYS);
    find(".days").className = `days num ${warn ? "warn" : "muted"}`;

    const input = find("input[type=number]");
    if (document.activeElement !== input) input.value = amount / 10000;
    const plan = find("select");
    const options = bank.offers.filter(item => item === o || isOpen(item, TODAY));
    plan.replaceChildren(...options.map(item => new Option(
      `${AUDIENCE[item.audience]} ${headline(item)}${item.days ? `・${item.days} 天` : ""}`, item.id)));
    if (!o) plan.prepend(new Option("目前沒有舊戶優惠", ""));
    plan.value = o?.id ?? "";
    find(".plan").hidden = plan.length < 2;
    find(".start").hidden = !o?.days;
    const start = find("input[type=date]");
    if (document.activeElement !== start) start.value = mine[bank.id].start ?? "";
    find(".capacity").textContent = !cap ? "" : over < 0 ? `還能存 ${wan(-over)}` : `上限 ${wan(cap)}`;
    // 有天數限制的優惠，到期日依開始日而不同，用活動截止日提醒會誤導。
    const calendar = find(".calendar");
    calendar.hidden = !usable || !o.calendar || Boolean(o.days);
    if (o?.calendar) calendar.href = o.calendar;
  }
  showTotal(Math.round(owned.reduce((sum, x) => sum + x.earn, 0)));
  $("deposited").textContent = owned.length ? `共存 ${wan(owned.reduce((sum, x) => sum + x.amount, 0))}` : "";
  const other = rank(banks.filter(b => !mine[b.id]), () => "new", TODAY).long[0];
  $("next").hidden = !other?.offer;
  if (other?.offer) $("next").textContent = `還有錢？下一家 ${other.bank.account} ${headline(other.offer)}`;
  renderPig(owned);
}

/* 存錢 */
let shownTotal = 0, goalTotal = 0, counting = 0;

// 存錢時等硬幣落到錢面，金額才往上跳。
function showTotal(target) {
  const write = value => {
    shownTotal = value;
    $("total").textContent = format.format(value);
    $("mini-total").textContent = `每月 ${format.format(value)} 元`;
  };
  goalTotal = target;
  cancelAnimationFrame(counting);
  if (calm.matches || !$("pig-art").classList.contains("saving")) return write(target);
  const from = shownTotal;
  const begin = performance.now() + TOSS + FALL;
  const step = time => {
    const done = Math.min(1, Math.max(0, (time - begin) / 600));
    write(Math.round(from + (target - from) * (1 - (1 - done) ** 3)));
    if (done < 1) counting = requestAnimationFrame(step);
  };
  counting = requestAnimationFrame(step);
}

let resting = 0;
// 硬幣拋進豬背，落到錢面。要在更新畫面之前呼叫，錢面才會等硬幣落下再升高。
function saveCoin(bank, from) {
  if (calm.matches) return;
  const pig = $("pig");
  const away = pig.getBoundingClientRect().bottom < 80;
  $("mini").classList.toggle("show", away);
  const picture = (away ? $("mini").querySelector("svg") : pig).getBoundingClientRect();
  const x = picture.left + picture.width * SLOT.x / 320;
  const y = picture.top + picture.height * SLOT.y / 236;
  const size = away ? .6 : 1;
  const at = (left, top, extra = "") => `translate(${left - 17}px, ${top - 17}px) ${extra}`;

  const coin = token(bank);
  coin.classList.add("coin-fly");
  paint(coin, bank);
  document.body.append(coin);
  const toss = coin.animate([
    { transform: at(from.left + from.width / 2, from.top + from.height / 2, "rotate(0)"), easing: "cubic-bezier(.3, 0, .4, 1)" },
    { transform: at(x, y - 54 * size, `rotate(360deg) scale(${size})`), offset: .72, easing: "ease-in" },
    { transform: at(x, y, `rotate(360deg) scale(${.25 * size}, ${size})`) },
  ], { duration: TOSS, fill: "both" });
  toss.onfinish = toss.oncancel = () => coin.remove();

  const top = Math.min(surface, BELLY.bottom - 6);
  const falling = svg("g", {}, svg("use", { href: "#gold", x: BELLY.x - 13, y: -13, width: 26, height: 26 }));
  falling.style.opacity = 0;
  $("falling").append(falling);
  const land = TOSS + FALL;
  const total = land + 350;
  const fall = falling.animate([
    { transform: `translateY(${BELLY.top - 16}px)`, opacity: 1, easing: "cubic-bezier(.5, 0, .9, .6)" },
    { transform: `translateY(${top}px)`, opacity: 1, offset: FALL / (total - TOSS), easing: "ease-out" },
    { transform: `translateY(${top + 20}px)`, opacity: 0 },
  ], { delay: TOSS, duration: total - TOSS });
  fall.onfinish = fall.oncancel = () => falling.remove();
  // 碰到錢面時濺起三滴。
  for (const [dx, height] of [[-26, 20], [4, 30], [28, 18]]) {
    const splash = svg("circle", { cx: BELLY.x, cy: top, r: 3.5, fill: "#ffd95a" });
    splash.style.opacity = 0;
    $("falling").append(splash);
    const jump = splash.animate([
      { transform: "none", opacity: 1, easing: "ease-out" },
      { transform: `translate(${dx * .6}px, ${-height}px)`, opacity: 1, easing: "ease-in" },
      { transform: `translate(${dx}px, 4px)`, opacity: 0 },
    ], { delay: land, duration: 450 });
    jump.onfinish = jump.oncancel = () => splash.remove();
  }

  const art = $("pig-art");
  art.classList.remove("saving");
  art.getBoundingClientRect();
  art.classList.add("saving");
  clearTimeout(resting);
  resting = setTimeout(() => {
    art.classList.remove("saving");
    $("mini").classList.remove("show");
    // 分頁在背景時動畫會暫停，最後一定要停在正確的金額。
    showTotal(goalTotal);
  }, land + 2800);
}

function toggle(bank, box) {
  const from = box.getBoundingClientRect();
  const zone = box.closest("section").id;
  const added = box.checked;
  if (added) mine[bank.id] = { view: "existing", amount: null, color: freeColor() };
  else delete mine[bank.id];
  if (added) saveCoin(bank, from);
  changed();
  const o = added && chosen(bank);
  $("said").textContent = !added ? `已從撲滿拿出 ${bank.account}`
    : o ? `${bank.account} 已放進撲滿，改看舊戶 ${headline(o)}` : `${bank.account} 目前沒有舊戶優惠。剛開戶的話，在撲滿下方改選新戶方案`;
  // 改看舊戶利率後，這家可能從短期那一區移到另一區。
  const card = [zone, "long", "short"].map(z => cards.get(`${z}:${bank.id}`)).find(c => c?.isConnected && !c.hidden);
  if (!card) return;
  card.querySelector(".coin input").focus({ preventScroll: true });
  card.scrollIntoView({ block: "nearest" });
}

// 重新排名後，讓每張卡從原本的位置滑到新位置。
function changed() {
  const before = new Map([...cards.values()].filter(c => c.isConnected && !c.hidden).map(c => [c, c.getBoundingClientRect().top]));
  save();
  renderRanking();
  renderJars();
  if (calm.matches) return;
  for (const [card, top] of before) {
    if (!card.isConnected || card.hidden) continue;
    const distance = top - card.getBoundingClientRect().top;
    if (distance) card.animate([{ transform: `translateY(${distance}px)` }, { transform: "none" }], { duration: 350, easing: "ease-out" });
  }
}

if (banks.length) {
  for (const zone of ["long", "short"]) {
    $(zone).querySelector(".show-all").addEventListener("click", () => { expanded[zone] = true; renderRanking(); });
  }
  renderRanking();
  renderJars();
}
