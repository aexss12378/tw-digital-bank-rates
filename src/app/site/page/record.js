// 使用者的紀錄：存在瀏覽器、自動備份、新舊戶身分，以及每個帳戶現在的狀況。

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
// plan：分錢用的。total 是總共多少錢，banks 是自己說已經有的，其中 fresh 還是新戶；open 是決定要開的，skip 是有但這次不放的。
/** @type {Plan} */
const plan = { total: null, banks: [], fresh: [], open: [], skip: [], ...kept.plan };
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
for (const key of ["banks", "fresh", "open"]) plan[key] = plan[key].filter(id => byId.has(id));
// 這次不放的，重新打開就全部放回來，不然自己會忘記拿掉過。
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
