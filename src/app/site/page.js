/** @type {<K extends keyof PageElements>(id: K) => PageElements[K]} */
const $ = id => /** @type {any} */ (document.getElementById(id));
const TOP = 20;
const WARN_DAYS = 30;
const JAR_TOP = 5;
const MOST_COINS = 8;
const MOST_EARNERS = 4;
// 硬幣的底色、邊、還沒存到的部分。mix 是好幾家合成的一枚。
const METALS = {
  gold: ["#f9bd1c", "#cf8a00", "#fff0c0"], silver: ["#b3bec9", "#7f8b98", "#eef1f4"],
  copper: ["#d58b60", "#a2572d", "#f8dfd0"], mix: ["#d9c79a", "#a58f55", "#f3ead0"],
};
const LINES = { gold: Number(document.body.dataset.gold), silver: Number(document.body.dataset.silver) };
goodRate = LINES.gold;
// 放得下硬幣的範圍，以及豬背投幣孔的中心（都是小豬圖裡的座標）。
const BELLY = { x: 130, y: 126, rx: 84, ry: 68 };
const SLOT = { x: 130, y: 40 };
// 硬幣拋到投幣孔、再落進肚子的時間，合起來要等於 CSS 的 --land。
const TOSS = 550, FALL = 320;

const now = new Date();
const TODAY = [now.getFullYear(), now.getMonth() + 1, now.getDate()].map(n => String(n).padStart(2, "0")).join("-");
/** @type {PageBank[]} */
const banks = JSON.parse($("data").textContent);
const byId = new Map(banks.map(b => [b.id, b]));
const calm = matchMedia("(prefers-reduced-motion: reduce)");

/** @type {(amount: number) => string} */
const yuan = amount => `${number.format(Math.round(amount))} 元`;
/** @type {(iso: string) => string} */
const slash = iso => iso.replaceAll("-", "/");
/** @type {(o: PageOffer) => string} */
const headline = o => `${o.tiers.length > 1 ? "最高 " : ""}${percent(topRate(o))}%`;
const AUDIENCE = { new: "新戶", existing: "舊戶", all: "新舊戶皆可", unclear: "適用對象待確認" };

/** @type {<K extends keyof HTMLElementTagNameMap>(tag: K, className?: string, ...children: (Node | string | null)[]) => HTMLElementTagNameMap[K]} */
function el(tag, className = "", ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children.filter(child => child !== null));
  return node;
}
const SVG = "http://www.w3.org/2000/svg";
/** @type {(tag: string, attributes: Record<string, string | number>, ...children: (Node | string)[]) => SVGElement} */
function svg(tag, attributes, ...children) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, String(value));
  node.append(...children);
  return node;
}

// mine：投進小豬的帳戶，例如 {richart: {view, amount, offer, start, until}}。until 是新戶身分的最後一天。
// amount 是 null 代表存滿；offer 是選定的方案；start 是有天數限制的優惠開始領的日子。
// 紀錄存在瀏覽器裡，at 是最後修改的時間。同一個瀏覽器裡的其他網頁檔可能共用儲存空間，所以用專案名稱當 key。
const RECORD = "tw-digital-bank-rates";
function fromBrowser(key) {
  try { return JSON.parse(localStorage.getItem(key)); } catch { return null; }
}
// 沒有的話，看以前分成三份存的（at 當作 0）；MOVED 是舊版存在檔案裡的紀錄（move.js），比較新才用。
/** @type {Kept} */
const kept = newerRecord(
  fromBrowser(RECORD) ?? { at: 0, accounts: fromBrowser("jars"), past: fromBrowser("past"), plan: fromBrowser("plan") },
  typeof MOVED === "object" ? MOVED : null);
/** @type {Accounts} */
let mine = kept.accounts || {};
// past：已經是舊戶的銀行。和 mine 分開存，帳戶拿出來也還記得。
/** @type {string[]} */
let past = kept.past || [];
// plan：分錢用的。total 是總共多少錢，skip 是不想開的，banks 是自己說已經有的，其中 fresh 還是新戶。
/** @type {Plan} */
const plan = { total: null, banks: [], fresh: [], skip: [], ...kept.plan };
const recordText = () => JSON.stringify({ accounts: mine, past, plan });
let savedText = recordText(), savedAt = fromBrowser(RECORD)?.at ?? 0, leaving = false;
function warn(text) {
  $("unsaved").textContent = text;
  $("unsaved").hidden = !text;
}
function reload() {
  leaving = true;
  location.reload();
}
// 別的分頁改過，就重新載入，不拿舊的蓋掉新的。
const changedElsewhere = () => (fromBrowser(RECORD)?.at ?? 0) !== savedAt;
function write(record) {
  const at = Math.max(Date.now(), savedAt + 1);
  try {
    localStorage.setItem(RECORD, JSON.stringify({ at, ...record }));
    savedAt = at;
    warn("");
    return true;
  } catch {
    warn("這個瀏覽器不能存資料，關掉網頁後修改就會不見");
    return false;
  }
}
function save() {
  const text = recordText();
  // 沒有修改就不動時間，才比得出哪一份比較新。
  if (leaving || text === savedText) return;
  if (changedElsewhere()) return reload();
  if (!write(JSON.parse(text))) return;
  savedText = text;
  backUp(true);
}
// 剛從檔案搬過來的，馬上存進瀏覽器。
if (kept.at > savedAt) write(JSON.parse(savedText));
document.addEventListener("visibilitychange", () => { if (!document.hidden && !leaving && changedElsewhere()) reload(); });
// 換成另一份紀錄（還原或清除），再重新載入。
function replaceAll(record) {
  if (!write(record)) return;
  try { for (const key of ["jars", "past", "plan"]) localStorage.removeItem(key); } catch {}
  reload();
}
// 自動備份：使用者選一次檔案，之後每次修改都寫進去。瀏覽器不支援時不顯示，仍可自己下載。
// backup 是 {handle, at, when}：選的檔案、備份到哪一次修改、什麼時候寫的。瀏覽器只准把檔案存在 IndexedDB。
/** @type {Backup | null} */
let backup = null, refused = false, writing = Promise.resolve();
const hasRecord = () => Boolean(Object.keys(mine).length || past.length || plan.total || plan.banks.length);
function backupStore(mode, act) {
  return new Promise((done, failed) => {
    const opening = indexedDB.open(RECORD, 1);
    opening.onupgradeneeded = () => opening.result.createObjectStore("backup");
    opening.onerror = () => failed(opening.error);
    opening.onsuccess = () => {
      const change = opening.result.transaction("backup", mode);
      const asked = act(change.objectStore("backup"));
      change.oncomplete = () => { opening.result.close(); done(asked.result); };
      change.onabort = () => { opening.result.close(); failed(change.error); };
    };
  });
}
const rememberBackup = () => backupStore("readwrite", store => store.put(backup, "file"));
function showBackup(problem = "") {
  const button = $("auto-backup"), done = backup?.at === savedAt;
  button.hidden = !("showSaveFilePicker" in window);
  button.disabled = done && !problem;
  button.textContent = problem || (!backup ? "開啟自動備份" : done ? `已自動備份 ${backup.when}` : "備份暫停了，點一下繼續");
}
// ask：可不可以跳出瀏覽器的詢問。拒絕過就不再問，要使用者自己點按鈕。
function backUp(ask) {
  // 要在使用者剛點下去時馬上問，所以不排在前一次寫入後面。空的紀錄不寫，免得蓋掉好的備份。
  if (!backup || !hasRecord()) return writing;
  const { handle } = backup, mode = { mode: "readwrite" };
  const allowed = handle.queryPermission(mode).then(now => now === "granted" || !ask || refused ? now : handle.requestPermission(mode));
  allowed.catch(() => {});
  writing = writing.then(async () => {
    if (await allowed !== "granted") { refused = ask || refused; return showBackup(); }
    if (backup?.handle !== handle || backup.at === savedAt || changedElsewhere()) return;
    const at = savedAt, text = recordText();
    const file = await handle.createWritable();
    await file.write(text);
    await file.close();
    backup = { handle, at, when: new Date().toLocaleString("zh-TW", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false }) };
    await rememberBackup();
    showBackup();
  }).catch(error => {
    if (error?.name === "NotFoundError") { backup = null; showBackup("找不到備份檔，重新選一個"); }
    else showBackup(error?.name === "SecurityError" ? "" : "備份沒有成功，點一下再試");
  });
  return writing;
}
async function turnOnBackup() {
  refused = false;
  if (backup) return backUp(true);
  try {
    const handle = await showSaveFilePicker({ suggestedName: "數位帳戶紀錄.json", types: [{ description: "備份檔", accept: { "application/json": [".json"] } }] });
    backup = { handle, at: null };
  } catch { return; /* 使用者按了取消。 */ }
  backUp(true);
}
async function loadBackup() {
  try { backup = await backupStore("readonly", store => store.get("file")) ?? null; } catch {}
  showBackup();
  // 上次關掉網頁前沒寫完的，補寫一次；這時不跳出詢問。
  if (backup && backup.at !== savedAt) backUp(false);
}
// 清除資料時，也忘記備份檔的位置；檔案本身留著。
async function clearAll() {
  backup = null;
  try { await backupStore("readwrite", store => store.delete("file")); } catch {}
  replaceAll({ accounts: {}, past: [], plan: null });
}
function setPast(id, isPast) {
  past = past.filter(item => item !== id);
  if (isPast) past.push(id);
}
/** @type {(bank: PageBank) => View} */
const viewOf = bank => standing(bank.id, mine[bank.id], past, TODAY);
// 銀行下架後移除之前存下的帳戶。
for (const id of Object.keys(mine)) if (!byId.has(id)) delete mine[id];
for (const key of ["banks", "fresh"]) plan[key] = plan[key].filter(id => byId.has(id));
// 拿掉的只算這一次：重新打開或換金額就全部重新算，不然自己會忘記拿掉過。
plan.skip = [];

/** @type {(bank: PageBank) => PageOffer | undefined} */
const savedOffer = bank => bank.offers.find(o => o.id === mine[bank.id].offer);
/** @type {(bank: PageBank) => void} */
function noteUntil(bank) {
  const o = savedOffer(bank);
  if (!o) return;
  mine[bank.id].until = newUntil(o, mine[bank.id].start);
  // 改了開始日或方案，新舊戶也跟著更正。
  if (o.audience === "new") setPast(bank.id, isGrown(mine[bank.id], TODAY));
}
// 已經過了新戶期的不重算，銀行再辦一次新戶優惠時才不會又變回新戶。
for (const id of Object.keys(mine)) isGrown(mine[id], TODAY) ? setPast(id, true) : noteUntil(byId.get(id));

/** @type {(bank: PageBank) => PageOffer | null} */
function chosen(bank) {
  if (isGrown(mine[bank.id], TODAY)) return afterNew(bank, TODAY);
  return savedOffer(bank)
    ?? bestLong(bank, viewOf(bank), TODAY) ?? bestShort(bank, viewOf(bank), TODAY);
}
// 這一家現在的狀況；usable 是 false 代表已經領不到。
/** @type {(bank: PageBank) => Jar} */
function jarOf(bank) {
  const saved = mine[bank.id];
  const o = chosen(bank);
  const usable = Boolean(o) && isUsable(o, saved.start, TODAY);
  const grown = isGrown(saved, TODAY);
  // 變成舊戶時錢還在裡面，金額不能跟著舊戶方案的建議改。
  const meant = (grown && savedOffer(bank)) || o;
  const amount = saved.amount ?? (meant ? usualAmount(meant) : 0);
  const cap = o && capOf(o);
  return {
    bank, o, usable, amount, cap, grown,
    earn: usable ? monthly(o, amount, TODAY) : 0,
    goal: o && stopAt(o)?.amount || amount,
    left: o && !grown ? daysRemaining(o, saved.start, TODAY) : null,
    metal: coinMetal(usable ? realRate(o, amount) : 0, LINES),
  };
}

/** @type {(bank: PageBank) => HTMLElement} */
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
// 顏色放在整頁共用的變數，清單和卡片上的同一家才會一起換色。
/** @type {(node: HTMLElement, bank: PageBank) => void} */
const paint = (node, bank) => node.style.setProperty("--color", `var(--c-${bank.id})`);

/** @type {(offers: PageOffer[]) => string | undefined} */
const nextStart = offers => offers.filter(o => isFuture(o, TODAY)).map(o => o.start).sort()[0];
const startText = iso => `${shortDate(iso, TODAY)} 開始`;

/* 排名 */
/** @type {Map<string, HTMLLIElement>} */
const cards = new Map();
let expanded = false;

// 還沒投的是一枚金幣插在豬背的投幣孔上，等人按下去；投過的換成一隻小豬，形狀和顏色都不同才分得清楚。
function insertCoin() {
  return svg("svg", { class: "insert", viewBox: "0 0 48 48", "aria-hidden": "true" },
    svg("use", { href: "#pig-back" }),
    svg("g", { "clip-path": "url(#above-slot)" },
      svg("g", { class: "drop" }, svg("use", { href: "#gold", x: 10, y: 4, width: 28, height: 28 }))));
}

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
  const open = el("button", "open", !bank.own_name || bank.account.includes(bank.name) ? null : el("span", "bank-name", `${bank.name} `), bank.account);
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
  const coin = el("label", "coin", box, insertCoin(),
    svg("svg", { class: "kept", viewBox: "0 0 304 226", "aria-hidden": "true" }, svg("use", { href: "#piglet" })));
  const ticket = el("button", "ticket num", el("span", "about"), el("span", "rate"));
  ticket.type = "button";
  // 按黃券就打開卡片，直接看新戶的條件。
  ticket.addEventListener("click", () => {
    if (more.hidden) open.click();
    const gift = more.querySelector(".gift");
    if (gift) gift.open = true;
  });
  const card = el("li", "bank",
    el("div", "sheet",
      el("div", "main", mark, el("div", "facts", el("h3", "", open), el("p", "about muted num")), el("p", "rate num"), coin),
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
    isFuture(o, TODAY) ? el("span", "task", startText(o.start)) : null), ...body);
}

/** @type {(o: PageOffer) => (Node | string)[]} */
const rateText = o => [o.tiers.length > 1 ? el("small", "", "最高 ") : "", percent(topRate(o)), el("small", "", "%")];
// 手機窄，「12/31 前加入」只留「12/31 前」。
/** @type {(list: any[]) => (Node | string)[]} */
const facts = list => list.flatMap((fact, i) => {
  const join = fact.endsWith("加入");
  return [i ? "・" : "", el("span", "", join ? fact.slice(0, -2) : fact, join ? el("span", "wide", "加入") : null)];
});

/** @type {(card: HTMLLIElement, row: Row) => void} */
function fillCard(card, { bank, old, easy, gift, soon }) {
  const owned = Boolean(mine[bank.id]);
  card.classList.toggle("in", owned);
  card.classList.toggle("soon", Boolean(soon));
  card.querySelector(".coin input").checked = owned;
  card.querySelector(".coin").title = owned ? "從撲滿拿出來" : "放進撲滿";
  card.querySelector(".sheet .about").replaceChildren(...facts([...(old ? oldFacts(old, !gift, soon, TODAY, easy)
    : [gift || viewOf(bank) === "existing" ? "舊戶沒有優惠" : "目前沒有優惠", !gift && soon && startText(soon)]),
    // 這次抓不到官網，用的是那一天的資料。
    bank.kept && `${shortDate(bank.kept, TODAY)} 的資料`].filter(Boolean)));
  const rate = card.querySelector(".sheet .rate");
  rate.classList.toggle("weak", isWeak(old, LINES.gold));
  rate.replaceChildren(...(old ? rateText(old) : []));

  const ticket = card.querySelector(".ticket");
  if (gift) {
    ticket.querySelector(".about").replaceChildren(...facts(giftFacts(gift, soon, TODAY)));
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
    fillCard(card, row);
    return [card];
  });
  $("ranking").querySelector("ol").replaceChildren(...shown);
  $("more-banks").hidden = !rest.length;
  $("more-banks").textContent = restText(rest);
}

/* 小豬 */
/** @type {Map<string, CoinNode>} */
const coins = new Map();
/** @type {Map<string, HTMLLIElement>} */
const jars = new Map();
/** @type {(id: string | null) => CoinNode | undefined} */
const coinOf = id => [...coins.values()].find(x => x.members.includes(id));

// 每枚都畫成半徑 30，再縮放成該有的大小。
/** @type {(key: string) => CoinNode} */
function makeCoin(key) {
  const bank = byId.get(key);
  const face = bank?.icon ? svg("image", { href: `icons/${bank.icon}`, x: -12, y: -12, width: 24, height: 24 })
    : svg("text", { "text-anchor": "middle", y: 6, "font-size": 17, "font-weight": 700 }, bank ? bank.account[0] : "");
  const node = svg("g", { class: "piece" }, svg("title", {}),
    svg("circle", { class: "pale", r: 30 }),
    svg("g", { "clip-path": "url(#round)" }, svg("path", { class: "money", d: "M-34 0q17-7 34 0t34 0V70H-34Z" })),
    svg("circle", { class: "rim", r: 28.4 }),
    ...(bank ? [svg("circle", { r: 17.5, fill: "#fff" })] : []), face,
    svg("path", { class: "shine", d: "M-22-7a23 23 0 0 1 13-14" }));
  // 從投幣孔掉下來。
  node.style.transform = `translate(${SLOT.x}px, ${SLOT.y - 24}px) scale(.6)`;
  node.addEventListener("click", () => openJar(coins.get(key).members));
  return { node, members: [], spot: null };
}

/** @type {(members: string[]) => void} */
function openJar(members) {
  if (members.length > 1 || !jars.get(members[0]).checkVisibility()) showAllJars();
  const jar = jars.get(members[0]);
  // 合成的那枚有好幾家，只帶到清單，不替使用者選一家。
  editJar(members.length === 1 ? members[0] : null);
  jar.querySelector(".pick:enabled, .calendar:not([hidden]), .start:not([hidden]), .amount input").focus({ preventScroll: true });
  jar.scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" });
}

// 正在改哪一家：那一行才出現「−」「＋」，小豬裡的那一枚維持原色，其他變淡。
/** @type {string | null} */
let editing = null;
/** @type {(id: string | null) => void} */
function editJar(id) {
  if (editing !== id) {
    const old = jars.get(editing);
    if (old) {
      old.classList.remove("editing");
      showPanel(old, null);
    }
    editing = id;
    jars.get(id)?.classList.add("editing");
  }
  lightCoin();
}
document.addEventListener("pointerdown", event => {
  if (editing && !event.target.closest(".jar.editing, #pig, #earners")) editJar(null);
});
// 一行下面同時只展開一種：選方案，或選哪天開始領。
/** @type {(jar: HTMLElement, name: string | null) => void} */
function showPanel(jar, name) {
  for (const [button, panel] of [[".pick", ".plan"], [".start", ".month"]]) {
    jar.querySelector(panel).hidden = panel !== name;
    jar.querySelector(button).setAttribute("aria-expanded", String(panel === name));
  }
}
function lightCoin() {
  const lit = coinOf(jars.has(editing) ? editing : null);
  for (const x of coins.values()) x.node.classList.toggle("dim", Boolean(lit) && x !== lit);
}

/** @type {(owned: Jar[]) => number} */
function shareOf(owned) {
  const goal = owned.reduce((sum, x) => sum + Math.max(x.goal, x.amount), 0);
  return goal ? owned.reduce((sum, x) => sum + x.amount, 0) / goal : 0;
}

// 位置只看有哪幾枚、多大；拉金額時不必重算。
/** @type {Layout} */
let layout = { key: "", spots: [] };
/** @type {(owned: Jar[]) => void} */
function renderPig(owned) {
  const picked = pickCoins(owned.map(x => ({ id: x.bank.id, amount: x.amount, goal: x.goal, metal: x.metal })), MOST_COINS);
  const layoutKey = picked.map(x => `${x.members.map(m => m.id)}:${x.r}`).join("|");
  if (layout.key !== layoutKey) layout = { key: layoutKey, spots: placeCoins(picked.map(x => x.r), BELLY) };
  const keys = new Set();
  const names = [];
  /** @type {[CoinNode, number][]} */
  const moves = picked.map(({ members, amount, goal }, i) => {
    const many = members.length > 1;
    const key = many ? "others" : members[0].id;
    keys.add(key);
    if (!coins.has(key)) {
      coins.set(key, makeCoin(key));
      $("coins").append(coins.get(key).node);
    }
    const x = coins.get(key);
    x.members = members.map(item => item.id);
    x.spot = layout.spots[i];
    const name = `${many ? `其他 ${members.length} 家` : byId.get(key).account} ${wan(amount)}`;
    names.push(name);
    x.node.querySelector("title").textContent = name;
    if (many) x.node.querySelector("text").textContent = `+${members.length}`;
    METALS[many ? "mix" : members[0].metal].forEach((color, n) => x.node.style.setProperty(["--face", "--rim", "--pale"][n], color));
    return [x, coinLevel(amount, goal)];
  });
  for (const [key, x] of coins) if (!keys.has(key)) { x.node.remove(); coins.delete(key); }
  $("coins").getBoundingClientRect();
  for (const [{ node, spot }, level] of moves) {
    node.style.transform = `translate(${spot.x}px, ${spot.y}px) scale(${spot.r / 30})`;
    node.querySelector(".money").style.transform = `translateY(${level === 1 ? -36 : 32 - 60 * level}px)`;
  }
  lightCoin();
  $("pig").classList.toggle("empty", !owned.length);
  $("pig").setAttribute("aria-label", !owned.length ? "空的小豬撲滿"
    : `小豬撲滿，存了 ${Math.round(shareOf(owned) * 100)}%：${names.join("、")}`);
}

// 選「哪天開戶」的小日曆；哪天開始領，照官網的規則算，在按鈕下面展開；選好就收起來。
/** @type {(bank: PageBank) => { button: HTMLButtonElement; panel: HTMLElement }} */
function startPicker(bank) {
  const button = el("button", "start num");
  const panel = el("div", "month num");
  button.type = "button";
  button.setAttribute("aria-expanded", "false");
  panel.hidden = true;
  panel.setAttribute("role", "group");
  panel.setAttribute("aria-label", `${bank.account} 哪天開戶`);
  let shown = "";

  const toggle = open => showPanel(jars.get(bank.id), open ? ".month" : null);
  const choose = date => {
    mine[bank.id].start = date;
    noteUntil(bank);
    save();
    renderJars();
    toggle(false);
    button.focus();
  };
  const plain = (className, text, label, onClick) => {
    const node = el("button", className, text);
    node.type = "button";
    if (label) node.setAttribute("aria-label", label);
    node.addEventListener("click", onClick);
    return node;
  };
  const turn = (by, label) => {
    const arrow = svg("svg", { viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": 2.5,
      "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" },
      svg("path", { d: by < 0 ? "M15 5l-7 7 7 7" : "M9 5l7 7-7 7" }));
    const node = plain("turn", arrow, label, () => {
      draw(moveMonth(shown, by));
      // 換月後按鈕會重畫，讓鍵盤留在同一個位置。
      /** @type {NodeListOf<HTMLButtonElement>} */
      const turns = panel.querySelectorAll(".turn");
      const same = turns[by < 0 ? 0 : 1];
      (same.disabled ? turns[0] : same).focus();
    });
    // 還沒到的月份不能選。
    node.disabled = by > 0 && shown >= TODAY.slice(0, 7);
    return node;
  };
  const draw = month => {
    shown = month;
    const { blanks, days } = monthDays(month);
    const picked = mine[bank.id].start;
    const [year, number] = month.split("-").map(Number);
    const grid = el("div", "grid", ...[..."日一二三四五六"].map(name => el("span", "muted", name)),
      ...days.map((date, i) => {
        const node = plain("day", String(i + 1), `${number} 月 ${i + 1} 日`, () => choose(date));
        node.disabled = date > TODAY;
        node.classList.toggle("today", date === TODAY);
        node.setAttribute("aria-pressed", String(date === picked));
        if (!i) node.style.gridColumnStart = String(blanks + 1);
        return node;
      }));
    panel.replaceChildren(
      el("div", "head", turn(-1, "上個月"), el("strong", "", `${year} 年 ${number} 月`), turn(1, "下個月")),
      grid,
      el("div", "foot", plain("", "今天", "", () => choose(TODAY)), picked ? plain("", "清除", "", () => choose(null)) : null));
  };

  button.addEventListener("click", () => {
    if (panel.hidden) draw((mine[bank.id].start ?? TODAY).slice(0, 7));
    toggle(panel.hidden);
    if (!panel.hidden) panel.scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" });
  });
  panel.addEventListener("keydown", event => {
    if (event.key === "Escape") {
      toggle(false);
      button.focus();
      return;
    }
    const step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[event.key];
    /** @type {NodeListOf<HTMLElement>} */
    const all = panel.querySelectorAll(".day:enabled");
    const at = [...all].findIndex(day => day === document.activeElement);
    if (!step || at < 0) return;
    event.preventDefault();
    all[at + step]?.focus();
  });
  return { button, panel };
}

/** @type {(bank: PageBank) => HTMLLIElement} */
function makeJar(bank) {
  const amount = el("input");
  Object.assign(amount, { type: "number", min: 0, step: "any", inputMode: "decimal" });
  amount.setAttribute("aria-label", `${bank.account} 存了多少萬元`);
  amount.addEventListener("input", () => {
    mine[bank.id].amount = amount.value === "" ? null : Math.max(0, Math.round(amount.valueAsNumber * 10000));
    save();
    renderJars();
  });
  // 改完才算數：存得比原本多就投一枚硬幣，改成 0 就是拿出來。
  let before = null;
  const begin = () => { before ??= jarOf(bank).amount; };
  const finish = () => {
    const start = before;
    before = null;
    if (start === null || !mine[bank.id]) return;
    const now = jarOf(bank).amount;
    if (!now && start) {
      // 復原時要回到原本的金額。
      mine[bank.id].amount = start;
      takeOut(bank);
    } else if (now > start) saveCoin(bank, icon.getBoundingClientRect());
  };
  amount.addEventListener("focus", () => {
    begin();
    editJar(bank.id);
  });
  amount.addEventListener("click", () => editJar(bank.id));
  amount.addEventListener("change", finish);
  amount.addEventListener("blur", () => { before = null; });
  amount.addEventListener("keydown", event => { if (event.key === "Enter") amount.blur(); });

  // 「−」「＋」一次 1 萬元，按住會連續加減。
  const stepper = (by, text, label) => {
    const button = el("button", "step", text);
    button.type = "button";
    button.setAttribute("aria-label", `${bank.account} ${label}`);
    const step = () => {
      mine[bank.id].amount = stepAmount(jarOf(bank).amount, by);
      amount.value = String(mine[bank.id].amount / 1e4);
      renderJars();
      if (!mine[bank.id].amount) stop();
    };
    let timer = 0;
    const stop = () => {
      if (!timer) return;
      clearTimeout(timer);
      timer = 0;
      finish();
    };
    const again = wait => { timer = setTimeout(() => { again(90); step(); }, wait); };
    button.addEventListener("pointerdown", event => {
      if (event.button) return;
      // 不搶走輸入框的焦點，手機鍵盤才不會一開一關。
      event.preventDefault();
      before = null;
      begin();
      again(450);
      step();
    });
    for (const type of ["pointerup", "pointerleave", "pointercancel"]) button.addEventListener(type, stop);
    // 用鍵盤按的時候沒有 pointerdown。
    button.addEventListener("click", event => {
      if (event.detail) return;
      before = null;
      begin();
      step();
      finish();
    });
    return button;
  };

  const plan = el("div", "plan num");
  plan.hidden = true;
  plan.setAttribute("role", "radiogroup");
  plan.setAttribute("aria-label", `${bank.account} 適用的方案`);
  plan.addEventListener("change", event => {
    const o = bank.offers.find(item => item.id === event.target.value);
    mine[bank.id] = { view: o.audience === "new" ? "new" : "existing", offer: o.id, amount: null, start: o.days ? TODAY : null };
    // 自己選了舊戶的方案，就是舊戶。
    if (o.audience === "existing") setPast(bank.id, true);
    noteUntil(bank);
    changed();
  });
  const pick = el("button", "pick");
  pick.type = "button";
  pick.setAttribute("aria-expanded", "false");
  pick.addEventListener("click", () => {
    editJar(bank.id);
    showPanel(jars.get(bank.id), plan.hidden ? ".plan" : null);
  });
  const { button: start, panel: days } = startPicker(bank);
  start.addEventListener("click", () => editJar(bank.id));
  const calendar = el("a", "calendar");
  calendar.download = "";
  calendar.title = "到期提醒：加到行事曆";
  const icon = token(bank);
  const out = el("button", "out", svg("svg", { viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": 3.4,
    "stroke-linecap": "round", "aria-hidden": "true" }, svg("path", { d: "M6 6l12 12M18 6L6 18" })));
  out.type = "button";
  out.title = "拿出來";
  out.setAttribute("aria-label", `把 ${bank.account} 從撲滿拿出來`);
  out.addEventListener("click", () => takeOut(bank));
  return el("li", "jar", el("div", "logo", icon, out),
    el("div", "who", el("h3", "", bank.account), el("p", "meta num", pick, calendar, start, el("span", "days"))),
    el("div", "amount num", stepper(-1, "−", "少存 1 萬元"), el("label", "", amount, el("small", "", "萬")), stepper(1, "＋", "多存 1 萬元")),
    el("p", "earn num"), plan, days);
}

// 只在載入和投幣時排順序，編輯時清單才不會跳來跳去。
let jarOrder = careFirst(Object.keys(mine).map(id => jarOf(byId.get(id))), WARN_DAYS).map(x => x.bank.id);
let allJars = false;
function showAllJars() {
  allJars = true;
  renderJars();
}

function renderJars() {
  jarOrder = jarOrder.filter(id => mine[id]);
  const owned = jarOrder.map(id => jarOf(byId.get(id)));
  for (const { bank, metal } of owned) document.documentElement.style.setProperty(`--c-${bank.id}`, METALS[metal][1]);
  save();
  $("jars").hidden = !owned.length;
  for (const [id, jar] of jars) if (!mine[id]) { jar.remove(); jars.delete(id); }
  for (const { bank, o, usable, amount, cap, grown, earn, left } of owned) {
    if (!jars.has(bank.id)) {
      jars.set(bank.id, makeJar(bank));
    }
    const place = jarOrder.indexOf(bank.id);
    const row = jars.get(bank.id);
    if ($("jar-list").children[place] !== row) $("jar-list").insertBefore(row, $("jar-list").children[place] ?? null);
    // 只多一家時直接列出，不必為它放一個按鈕。
    row.hidden = !allJars && place >= JAR_TOP && jarOrder.length > JAR_TOP + 1;
    const find = selector => jars.get(bank.id).querySelector(selector);
    find(".earn").textContent = `${Math.round(earn) > 0 ? "+" : ""}${number.format(Math.round(earn))}`;

    const over = cap ? amount - cap : 0;
    const next = nextStart(forView(bank, viewOf(bank)));
    const status = grown ? "新戶優惠結束" : !o ? (next ? startText(next) : "沒有舊戶優惠")
      : !usable ? "已到期，該換了"
      : o.need > amount ? `要存到 ${wan(o.need)}`
      : over > 0 ? `多存了 ${wan(over)}`
      : left !== null && o.days && firstDay(o, mine[bank.id].start) > TODAY ? `${startText(firstDay(o, mine[bank.id].start))}`
      : left === null ? (o.days ? `可領 ${o.days} 天` : "") : left === 0 ? "今天到期" : `剩 ${left} 天`;
    const warn = grown || (!usable && !(!o && next)) || over > 0 || o?.need > amount || (left !== null && left <= WARN_DAYS);
    // 剩幾天可以點：有到期日的加到行事曆，看開始日的選哪天開始領。其他狀況只是文字。
    const fine = usable && !(over > 0 || o.need > amount);
    // 開始日選錯而變成舊戶時，還要能改回來。
    const shown = grown ? (mine[bank.id].start && savedOffer(bank) ? ".start" : ".days") : o?.days && (fine || !usable) ? ".start" : fine && o.calendar ? ".calendar" : ".days";
    for (const name of [".start", ".calendar", ".days"]) {
      const node = find(name);
      node.hidden = name !== shown || !status;
      node.textContent = status;
      node.classList.toggle("warn", Boolean(warn));
    }
    if (o?.calendar) find(".calendar").href = o.calendar;
    find(".calendar").setAttribute("aria-label", `${status}，把 ${bank.account} 到期日加到行事曆`);
    find(".start").setAttribute("aria-label", `${status}，選 ${bank.account} 哪天開戶`);
    if (shown !== ".start") find(".month").hidden = true;

    const input = find("input[type=number]");
    if (document.activeElement !== input) input.value = amount / 10000;
    input.style.width = `${Math.max(1, input.value.length) + .2}ch`;
    const plan = find(".plan");
    const open = bank.offers.filter(item => item === o || isOpen(item, TODAY) && !(grown && item.audience === "new"));
    // 方案沒有變就不重畫，鍵盤焦點才不會跑掉。
    const ids = open.map(item => item.id).join();
    if (plan.dataset.ids !== ids) {
      plan.dataset.ids = ids;
      plan.replaceChildren(...open.map(item => {
        const radio = el("input");
        Object.assign(radio, { type: "radio", name: `plan-${bank.id}`, value: item.id });
        const who = item.restricted ? "限身分" : item.audience === "all" ? "" : AUDIENCE[item.audience];
        const closed = item.join_by && daysUntil(item.join_by, TODAY) < 0;
        const note = [item.days && `${item.days} 天`, closed && "已截止加入"].filter(Boolean).join("・");
        return el("label", "chip", radio, [who, `${percent(topRate(item))}%`].filter(Boolean).join(" "), note ? el("small", "", note) : null);
      }));
    }
    for (const radio of plan.querySelectorAll("input")) radio.checked = radio.value === o?.id;
    // 只有一個方案時沒得選，利率就只是文字。
    const pick = find(".pick");
    pick.textContent = o ? `${percent(topRate(o))}%` : "選方案";
    pick.disabled = open.length < (o ? 2 : 1);
    pick.hidden = !o && !open.length;
    pick.setAttribute("aria-label", pick.disabled ? pick.textContent : `${pick.textContent}，換 ${bank.account} 的方案`);
    if (pick.disabled) plan.hidden = true;
    find(".amount").hidden = !o && !grown;
  }
  showTotal(Math.round(owned.reduce((sum, x) => sum + x.earn, 0)));
  $("deposited").textContent = owned.length ? `共存 ${wan(owned.reduce((sum, x) => sum + x.amount, 0))}` : "";
  const hidden = [...jars.values()].filter(row => row.hidden).length;
  $("more-jars").hidden = !hidden;
  $("more-jars").textContent = `還有 ${hidden} 家`;
  renderEarners(owned);
  renderAgenda(owned);
  renderSplit();
  renderPig(Object.keys(mine).map(id => owned[jarOrder.indexOf(id)]));
}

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

/* 手機的底部分頁。電腦上全部都看得到，切換只影響手機。 */
const phone = matchMedia("(max-width: 700px)");
/** @type {Record<string, number>} */
const scrolled = {};
/** @type {(tab: string) => void} */
function setTab(tab) {
  const before = document.body.dataset.tab;
  if (tab !== before) scrolled[before] = scrollY;
  document.body.dataset.tab = tab;
  try { sessionStorage.setItem("tab", tab); } catch {}
  for (const button of $("tabs").querySelectorAll("button")) {
    if (button.dataset.go === tab) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  if (tab === "mine") $("tabs").querySelector("[data-go=mine]").classList.remove("news");
  if (!phone.matches) return;
  if (tab === "split" && !splitOpen) { splitOpen = true; renderSplit(); }
  // 再按一次同一個分頁就回到最上面；換回來時停在原本看到的地方。
  scrollTo({ top: tab === before ? 0 : scrolled[tab] ?? 0, behavior: "instant" });
}
// 每月利息是誰給的：越長的一段給得越多，按下去看那一家。
/** @type {Map<string, HTMLButtonElement>} */
const earners = new Map();
/** @type {(owned: Jar[]) => void} */
function renderEarners(owned) {
  const parts = splitEarners(owned.map(x => ({ id: x.bank.id, earn: x.earn })), MOST_EARNERS);
  const keyOf = ids => ids.length > 1 ? "others" : ids[0];
  const keys = new Set(parts.map(part => keyOf(part.ids)));
  for (const [key, node] of earners) if (!keys.has(key)) { node.remove(); earners.delete(key); }
  parts.forEach(({ ids, earn }, i) => {
    const key = keyOf(ids);
    const many = ids.length > 1;
    if (!earners.has(key)) {
      const button = el("button", "");
      button.type = "button";
      button.append(many ? el("span", "more-banks") : token(byId.get(key)).firstChild, el("b", ""));
      button.addEventListener("click", () => openJar(button.ids));
      earners.set(key, button);
    }
    const node = earners.get(key);
    node.ids = ids;
    node.style.flexGrow = String(Math.round(earn));
    node.querySelector("b").textContent = number.format(Math.round(earn));
    if (many) node.querySelector("span").textContent = `${ids.length} 家`;
    node.setAttribute("aria-label", `${many ? `其他 ${ids.length} 家` : byId.get(key).account} 每月 ${yuan(earn)}`);
    if ($("earners").children[i] !== node) $("earners").insertBefore(node, $("earners").children[i] ?? null);
  });
  // 只有一家時，長條只是把上面的數字再寫一次。
  $("earners").hidden = parts.length < 2;
  // 金額上萬時一排放不進手機，改成圖示在上、金額在下。
  $("earners").classList.toggle("tall", parts.reduce((sum, part) => sum + part.earn, 0) >= 1e4);
}

/* 優惠日曆 */
const AGENDA_TOP = 3;
let agendaMonth = TODAY.slice(0, 7);
/** @type {CalendarDay[]} */
let agenda = [];
/** @type {(owned: Jar[]) => void} */
function renderAgenda(owned) {
  agenda = calendarEvents(banks, owned.map(({ bank, o, usable, amount }) =>
    ({ id: bank.id, amount, date: usable ? lastDay(o, mine[bank.id].start) : null })), viewOf, TODAY);
  $("agenda").hidden = !agenda.length;
  drawAgenda();
}

const agendaIcon = id => {
  const bank = byId.get(id);
  if (!bank.icon) return el("span", "face", bank.account[0]);
  const image = el("img", "face");
  image.src = `icons/${bank.icon}`;
  image.alt = "";
  return image;
};
// 好幾家疊在一起，第一家在最上面。
const stackOf = items => el("span", "stack", ...[...new Set(items.map(x => x.id))].slice(0, 3).reverse().map(agendaIcon));
const namesOf = items => items.length > 1 ? `${items.length} 家` : byId.get(items[0].id).account;

function drawAgenda() {
  const days = monthWeeks(agendaMonth);
  const events = new Map(agenda.map(day => [day.date, day]));
  const due = agenda.find(day => day.due.length);
  const join = agenda.find(day => day.join.length);
  const wait = date => ["今天", "明天"][daysUntil(date, TODAY)] ?? `${daysUntil(date, TODAY)} 天後`;
  // 只放圖示才不會折行；是哪一家，點日期看得到。
  const next = (date, items, what) => [wait(date), stackOf(items), el("span", "spoken", namesOf(items)), what];
  // 今年的不寫年份。
  const [year, shownMonth] = agendaMonth.split("-").map(Number);
  $("agenda-title").replaceChildren(`${shownMonth} 月`, year === Number(TODAY.slice(0, 4)) ? "" : el("small", "muted", ` ${year}`));
  // 不管翻到哪個月，都寫著下一件事，月底才不會漏看下個月的。
  $("agenda-soon").replaceChildren(...(due ? next(due.date, due.due, "到期") : join ? next(join.date, join.join, "截止") : []));
  $("agenda-back").disabled = agendaMonth <= TODAY.slice(0, 7);
  $("agenda-next").disabled = !agenda.length || agenda.at(-1).date.slice(0, 7) <= agendaMonth;
  $("agenda-days").replaceChildren(...days.map((date, i) => {
    const event = events.get(date);
    const [, month, number] = date.split("-").map(Number);
    const plain = () => el("span", "", String(number));
    const state = `${date.startsWith(agendaMonth) ? "" : " outside"}${date < TODAY ? " past" : ""}${date === TODAY ? " today" : ""}`;
    if (!event) return el("span", `cell${state}`, plain());
    // 自己的錢放圖示，別家只放綠點；自己還沒有到期日時，改放別家的圖示。
    const others = [...event.join, ...event.start];
    const shown = due ? event.due : others;
    const node = el("button", `cell${state}`,
      shown.length ? stackOf(shown) : plain(),
      shown.length ? el("span", "date", String(number)) : null,
      due && others.length ? el("span", "other") : null);
    node.type = "button";
    node.setAttribute("aria-haspopup", "dialog");
    node.setAttribute("aria-label", [`${month} 月 ${number} 日`, event.due.length && `${namesOf(event.due)} 到期`,
      event.join.length && `${namesOf(event.join)} 截止加入`, event.start.length && `${namesOf(event.start)} 開始`].filter(Boolean).join("，"));
    node.addEventListener("click", () => openDay(event, i, node));
    return node;
  }));
}

// 從那一格長出泡泡，列出當天每一家。上面三週往下長，其他往上長；往上會超出網頁頂端時改成往下。
/** @type {(day: CalendarDay, at: number, cell: HTMLElement) => void} */
function openDay({ date, due, join, start }, at, cell) {
  const day = shortDate(date, TODAY);
  const part = (title, items, value) => {
    if (!items.length) return [];
    const rows = items.map(item => el("li", "", agendaIcon(item.id), el("span", "", byId.get(item.id).account), value(item)));
    const list = el("ul", "", ...rows);
    // 只多一家時直接列出，不必為它放一個按鈕。
    if (rows.length > AGENDA_TOP + 1) {
      rows.slice(AGENDA_TOP).forEach(row => { row.hidden = true; });
      const all = el("button", "act", `還有 ${rows.length - AGENDA_TOP} 家`);
      all.type = "button";
      all.addEventListener("click", () => {
        rows.forEach(row => { row.hidden = false; });
        all.parentElement.remove();
        place();
        pin.focus({ preventScroll: true });
      });
      list.append(el("li", "", all));
    }
    return [el("p", "", title), list];
  };
  const rate = item => el("strong", "", `${percent(item.rate)}%`);
  const pin = el("button", "pin", String(Number(date.slice(8))));
  pin.type = "button";
  pin.setAttribute("aria-label", "關閉");
  const veil = el("div", "veil");
  const bubble = el("div", "bubble num", pin,
    ...part(`${day} 到期，記得搬錢`, due, item => el("span", "", wan(item.amount))),
    ...part(`${day} 前加入`, join, rate), ...part(`${day} 開始`, start, rate));
  bubble.setAttribute("role", "dialog");
  bubble.setAttribute("aria-label", cell.getAttribute("aria-label"));
  bubble.style.setProperty("--column", String(at % 7));
  bubble.style.setProperty("--row", String(Math.floor(at / 7)));
  const place = () => {
    bubble.classList.toggle("up", at >= 21);
    bubble.classList.toggle("down", at < 21);
    // 用版面的位置算，不受展開動畫的縮放影響。
    const top = $("agenda-days").getBoundingClientRect().top + scrollY + bubble.offsetTop;
    if (top < 8) bubble.classList.replace("up", "down");
  };
  const remove = () => {
    veil.remove();
    bubble.remove();
    cell.classList.remove("opened");
  };
  const close = () => {
    remove();
    cell.focus({ preventScroll: true });
  };
  veil.addEventListener("click", close);
  pin.addEventListener("click", close);
  bubble.addEventListener("keydown", event => { if (event.key === "Escape") close(); });
  // 用鍵盤離開泡泡時收起來，焦點才不會跑到被蓋住的日期上。
  bubble.addEventListener("focusout", event => {
    if (event.relatedTarget && !bubble.contains(event.relatedTarget)) remove();
  });
  cell.classList.add("opened");
  $("agenda").append(veil);
  $("agenda-days").append(bubble);
  place();
  pin.focus({ preventScroll: true });
  bubble.scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" });
}

/** @type {(by: number) => void} */
function turnAgenda(by) {
  agendaMonth = moveMonth(agendaMonth, by);
  drawAgenda();
  // 翻到底時按鈕不能再按，把鍵盤移到另一個按鈕上。
  /** @type {("agenda-back" | "agenda-next")[]} */
  const [same, other] = by < 0 ? ["agenda-back", "agenda-next"] : ["agenda-next", "agenda-back"];
  if ($(same).disabled) $(other).focus({ preventScroll: true });
}

/* 存錢 */
let shownTotal = 0, goalTotal = 0, counting = 0;

// 存錢時等硬幣落進肚子，金額才往上跳。
/** @type {(target: number) => void} */
function showTotal(target) {
  const write = value => {
    shownTotal = value;
    $("total").textContent = number.format(value);
    $("undo-total").textContent = `每月 ${number.format(value)} 元`;
    $("total").parentElement.classList.toggle("long", value >= 1e6);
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

const isPigAway = () => $("pig").getBoundingClientRect().bottom < 80;
let resting = 0;
// 硬幣拋進豬背，落進肚子。要在更新畫面之前呼叫，肚子裡的硬幣才會等它落下再動。
/** @type {(bank: PageBank, from: DOMRect) => void} */
function saveCoin(bank, from) {
  if (calm.matches) return;
  // 大的小豬不在畫面上時，投給訊息條上的小小豬；訊息條沒出現（例如在改金額）就不演。
  const away = isPigAway();
  if (away && !$("undo").checkVisibility()) return;
  const picture = (away ? $("undo").querySelector("svg") : $("pig")).getBoundingClientRect();
  const x = picture.left + picture.width * SLOT.x / 320;
  const y = picture.top + picture.height * SLOT.y / 236;
  const size = away ? .7 : 1;
  // 大的小豬跟著頁面捲動，硬幣也要跟著，才會落在豬背上；訊息條則固定不動。
  const [dx, dy] = away ? [0, 0] : [scrollX, scrollY];
  const at = (left, top, extra) => `translate(${left + dx - 17}px, ${top + dy - 17}px) ${extra}`;

  const coin = token(bank);
  coin.classList.add("coin-fly");
  if (away) coin.style.position = "fixed";
  paint(coin, bank);
  document.body.append(coin);
  const toss = coin.animate([
    { transform: at(from.left + from.width / 2, from.top + from.height / 2, "rotate(0)"), easing: "cubic-bezier(.3, 0, .4, 1)" },
    { transform: at(x, y - 54 * size, `rotate(360deg) scale(${size})`), offset: .72, easing: "ease-in" },
    { transform: at(x, y, `rotate(360deg) scale(${.25 * size}, ${size})`) },
  ], { duration: TOSS, fill: "both" });
  toss.onfinish = toss.oncancel = () => coin.remove();

  // 新的一家由它自己的硬幣落下（見 renderPig）；已經在裡面的，掉一枚小金幣進它的硬幣裡。
  const target = coinOf(bank.id);
  const spot = target?.spot ?? { x: BELLY.x, y: BELLY.y + 30 };
  const falling = svg("g", {}, svg("use", { href: "#gold", x: -9, y: -9, width: 18, height: 18 }));
  falling.style.opacity = "0";
  if (target) $("falling").append(falling);
  const land = TOSS + FALL;
  const total = land + 350;
  const fall = falling.animate([
    { transform: `translate(${SLOT.x}px, ${SLOT.y}px)`, opacity: 1, easing: "cubic-bezier(.5, 0, .9, .6)" },
    { transform: `translate(${spot.x}px, ${spot.y}px)`, opacity: 1, offset: FALL / (total - TOSS), easing: "ease-out" },
    { transform: `translate(${spot.x}px, ${spot.y + 6}px)`, opacity: 0 },
  ], { delay: TOSS, duration: total - TOSS });
  fall.onfinish = fall.oncancel = () => falling.remove();
  // 落下時彈出三點金光。
  for (const [dx, height] of [[-26, 20], [4, 30], [28, 18]]) {
    const splash = svg("circle", { cx: spot.x, cy: spot.y, r: 3.5, fill: "#ffd95a" });
    splash.style.opacity = "0";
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
    // 分頁在背景時動畫會暫停，最後一定要停在正確的金額。
    showTotal(goalTotal);
  }, land + 2800);
}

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

// 螢幕夠寬時日曆放在小豬右邊，不夠寬就放在存摺下面。寬度要和 CSS 的一樣。
const roomy = matchMedia("(min-width: 1100px)");
const placeAgenda = () => roomy.matches ? document.querySelector(".hero .wrap").append($("agenda")) : $("jars").after($("agenda"));

// 會換掉現有紀錄的按鈕，要按第二次才做；還沒有紀錄就直接做。
/** @type {(button: HTMLButtonElement, question: string, act: () => void) => void} */
function sureFirst(button, question, act) {
  const text = button.textContent;
  let sure = false;
  const reset = () => { sure = false; button.textContent = text; };
  button.addEventListener("click", () => {
    if (sure || !hasRecord()) { reset(); return void act(); }
    sure = true;
    button.textContent = question;
  });
  button.addEventListener("blur", reset);
}
sureFirst($("clear"), "確定清除？無法復原", clearAll);
$("backup").addEventListener("click", () => {
  const link = el("a");
  link.href = URL.createObjectURL(new Blob([recordText()], { type: "application/json" }));
  link.download = `數位帳戶紀錄-${TODAY}.json`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
});
sureFirst($("restore"), "會換掉現在的紀錄，確定？", () => $("backup-file").click());
$("backup-file").addEventListener("change", async event => {
  const file = event.target.files[0];
  event.target.value = "";
  const record = file && readBackup(await file.text());
  if (record) replaceAll(record);
  else if (file) warn("這不是這個網頁的備份檔，紀錄沒有改變");
});

if (banks.length) {
  placeAgenda();
  $("auto-backup").addEventListener("click", turnOnBackup);
  loadBackup();
  roomy.addEventListener("change", placeAgenda);
  $("more-jars").addEventListener("click", showAllJars);
  const screen = $("split-total");
  const show = text => {
    screen.value = text;
    // 太長時看得到最後打的字。
    screen.scrollLeft = screen.scrollWidth;
    const total = Math.round(sumWan(text) * 1e4) || null;
    if (total !== plan.total) plan.skip = [];
    plan.total = total;
    save();
    renderSplit();
  };
  screen.value = plan.total ? String(plan.total / 1e4) : "";
  $("calc").classList.toggle("typing", !plan.total);
  screen.addEventListener("focus", () => $("calc").classList.add("typing"));
  screen.addEventListener("click", () => $("calc").classList.add("typing"));
  screen.addEventListener("input", () => { done = false; show(screen.value.replaceAll("＋", "+").replace(/[^\d.+]/g, "")); });
  // 算完以後再按數字，是重新輸入，不是接在後面。
  let done = true;
  const fold = () => { if (plan.total) $("calc").classList.remove("typing"); };
  const equals = () => {
    show(pressKey(screen.value, "="));
    done = true;
    // 選起來，用鍵盤打字時才會直接換掉；手機用畫面上的按鍵，不需要。
    if (phone.matches) screen.blur();
    else screen.select();
    fold();
  };
  screen.addEventListener("keydown", event => {
    if (event.key !== "Enter" && event.key !== "=") return;
    event.preventDefault();
    equals();
  });
  $("keys").addEventListener("click", event => {
    const { key } = event.target.dataset;
    if (key === "=") return equals();
    if (!key) return;
    show(pressKey(done && /[\d.]/.test(key) ? "" : screen.value, key));
    done = false;
  });
  const openCalc = open => {
    splitOpen = open;
    renderSplit();
    if (open) {
      done = true;
      screen.focus({ preventScroll: true });
      screen.select();
    } else $("calc-open").focus({ preventScroll: true });
  };
  $("calc-open").addEventListener("click", () => openCalc(!splitOpen));
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && splitOpen && !phone.matches) openCalc(false);
  });
  // 按旁邊就收起來。用 pointerdown，這時候按到的東西還在畫面上，才分得出是裡面還是外面。
  document.addEventListener("pointerdown", event => {
    if (phone.matches) {
      if (!$("calc").contains(event.target)) { fold(); done = true; }
    } else if (splitOpen && !$("split").contains(event.target) && !$("calc-open").contains(event.target)) {
      splitOpen = false;
      renderSplit();
    }
  });
  $("split-apply").addEventListener("click", applySplit);
  document.addEventListener("click", event => {
    const to = event.target.closest("[data-go]");
    if (to) setTab(to.dataset.go);
  });
  $("agenda-back").addEventListener("click", () => turnAgenda(-1));
  $("agenda-next").addEventListener("click", () => turnAgenda(1));
  $("undo-button").addEventListener("click", () => {
    $("undo").hidden = true;
    undo();
  });
  $("more-banks").addEventListener("click", () => { expanded = true; renderRanking(); });
  renderRanking();
  renderJars();
  let opened = null;
  try { opened = sessionStorage.getItem("tab"); } catch {}
  // 已經有帳戶的人先看自己的錢，第一次來的先看排名。
  setTab(["rank", "split", "mine"].includes(opened) ? opened : jarOrder.length ? "mine" : "rank");
}
