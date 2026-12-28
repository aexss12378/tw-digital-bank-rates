// 利息、天數與分區的計算。不碰畫面，所以可以單獨測試。
const LONG_DAYS = 90;
const EXAMPLE = 300000;
const YEAR = 365;
// 利率到這裡以上才值得繼續存；網頁會換成設定檔裡金幣的標準。
let goodRate = 2;

/** @type {(iso: string) => number} */
const dayNumber = iso => {
  const [year, month, day] = iso.split("-").map(Number);
  return Date.UTC(year, month - 1, day) / 864e5;
};
// 今天到某一天還有幾天；0 是今天，負數是已經過了。
/** @type {(iso: string, today: string) => number} */
const daysUntil = (iso, today) => dayNumber(iso) - dayNumber(today);

/** @type {(n: number) => string} */
const isoOf = n => new Date(n * 864e5).toISOString().slice(0, 10);
// 某個月的某一天；沒有那一天（例如 2/30）就是月底。by 是往後幾個月。
/** @type {(iso: string, by: number, day: number) => string} */
function dayInMonth(iso, by, day) {
  const [year, month] = iso.split("-").map(Number);
  const last = new Date(Date.UTC(year, month + by, 0)).getUTCDate();
  return isoOf(Date.UTC(year, month - 1 + by, Math.min(day, last)) / 864e5);
}
/** @type {(iso: string) => number} */
const dateOf = iso => Number(iso.slice(8));
// 落在星期一到五的放假日，來自人事行政總處的辦公日曆表：https://data.gov.tw/dataset/14718
// 每年公布下一年的之後要補上；還沒補的年份只跳過週末，到期日會早幾天，不會晚。
const HOLIDAYS = new Set(`2026-12-25
  2027-01-01 2027-02-04 2027-02-05 2027-02-08 2027-02-09 2027-02-10 2027-03-01 2027-04-05 2027-04-06
  2027-04-30 2027-06-09 2027-09-15 2027-09-28 2027-10-11 2027-10-25 2027-12-24 2027-12-31`.split(/\s+/));
/** @type {(iso: string) => string} */
function nextWorkday(iso) {
  let n = dayNumber(iso) + 1;
  while ([0, 6].includes(new Date(n * 864e5).getUTCDay()) || HOLIDAYS.has(isoOf(n))) n++;
  return isoOf(n);
}
/* 有天數限制的優惠，照官網的規則算。joined 是開戶（或完成條件）那天。 */
// 從哪天開始領。
/** @type {Record<NonNullable<PageOffer["starts"]>, (joined: string) => string>} */
const FIRST_DAY = {
  joined: joined => joined,
  next_day: joined => isoOf(dayNumber(joined) + 1),
  next_workday: nextWorkday,
  next_month_1st: joined => dayInMonth(joined, 1, 1),
  next_month_21st: joined => dayInMonth(joined, 1, 21),
  month_21st: joined => dateOf(joined) < 21 ? dayInMonth(joined, 0, 21) : joined,
  cutoff_18th: joined => dayInMonth(joined, dateOf(joined) <= 18 ? 0 : 1, 21),
};
/** @type {(o: PageOffer, joined: string) => string} */
const firstDay = (o, joined) => FIRST_DAY[o.starts ?? "joined"](joined);
// 領到哪天，含那一天。
/** @type {(o: PageOffer, joined: string) => string} */
function finalDay(o, joined) {
  const first = firstDay(o, joined);
  if (o.ends === "next_month_end") return dayInMonth(joined, 1, 31);
  if (o.ends === "next_month_20th") return dayInMonth(joined, 1, 20);
  if (o.ends !== "months") return isoOf(dayNumber(first) + o.days - 1);
  // 「1 個月」到下個月同一天的前一天；下個月沒有那一天，就到月底。
  const same = dayInMonth(first, Math.round(o.days * 12 / YEAR), dateOf(first));
  return dateOf(same) === dateOf(first) ? isoOf(dayNumber(same) - 1) : same;
}

// 小日曆的一個月，星期日排第一；blanks 是 1 號前面空幾格。
const monthDays = month => {
  const [year, number] = month.split("-").map(Number);
  const count = new Date(Date.UTC(year, number, 0)).getUTCDate();
  return {
    blanks: new Date(Date.UTC(year, number - 1, 1)).getUTCDay(),
    days: Array.from({ length: count }, (_, i) => `${month}-${String(i + 1).padStart(2, "0")}`),
  };
};
/** @type {(month: string, by: number) => string} */
const moveMonth = (month, by) => {
  const [year, number] = month.split("-").map(Number);
  return new Date(Date.UTC(year, number - 1 + by, 1)).toISOString().slice(0, 7);
};

/** @type {(o: PageOffer, today: string) => boolean} */
const isEnded = (o, today) => Boolean(o.end) && daysUntil(o.end, today) < 0;
/** @type {(o: PageOffer, today: string) => boolean} */
const isFuture = (o, today) => Boolean(o.start) && daysUntil(o.start, today) > 0;
/** @type {(o: PageOffer, today: string) => boolean} */
const isOpen = (o, today) => !isEnded(o, today) && !isFuture(o, today);
// 來得及加入，而且一般人都能用，才排名次。
/** @type {(o: PageOffer, today: string) => boolean} */
const isJoinable = (o, today) => isOpen(o, today) && !o.restricted && !(o.join_by && daysUntil(o.join_by, today) < 0);

// 全頁用同一種寫法：最多三位小數，結尾的 0 不寫。
/** @type {(rate: number) => string} */
const percent = rate => String(Number(rate.toFixed(3)));
/** @type {(o: PageOffer) => number} */
const topRate = o => Math.max(...o.tiers.map(t => t.rate));
/** @type {(o: PageOffer) => number | null} */
const capOf = o => o.tiers.at(-1).up_to;
// 按「投進」和試算都用建議存的金額；沒有建議時（沒有上限，或上限大到存不滿）用 30 萬元舉例。
/** @type {(o: PageOffer) => number} */
const usualAmount = o => stopAt(o)?.amount ?? Math.max(EXAMPLE, o.need ?? 0);

// 分段累進：每一段利率只適用落在那一段裡的錢。
// need 是銀行要求至少放多少錢；沒放到就拿不到優惠，只算沒有上限的那段（牌告利率）。
/** @type {(o: PageOffer, amount: number) => number} */
function yearly(o, amount) {
  if (o.need && amount < o.need) return capOf(o) ? 0 : amount * o.tiers.at(-1).rate / 100;
  let from = 0, sum = 0;
  for (const { rate, up_to } of o.tiers) {
    sum += Math.max(0, Math.min(amount, up_to ?? Infinity) - from) * rate / 100;
    from = up_to ?? Infinity;
  }
  return sum;
}

// 高利率能領幾天；官網沒寫天數就算到活動結束那天，也沒有結束日就當作可以長期放。
/** @type {(o: PageOffer, today: string) => number} */
function lengthOf(o, today) {
  if (!o.days) return o.end ? daysUntil(o.end, today) + 1 : Infinity;
  const joined = isFuture(o, today) ? o.start : today;
  return daysUntil(finalDay(o, joined), firstDay(o, joined)) + 1;
}
// 有天數限制的優惠，活動截止日其實是最晚加入的日子。
/** @type {(o: PageOffer) => string | null} */
const joinBy = o => o.join_by ?? (o.days ? o.end : null);
// 「3 個月」遇到 2 月只有 89 天，分區時照官網寫的長度，才不會換月就跳區。
/** @type {(o: PageOffer, today: string) => boolean} */
const isLong = (o, today) => (o.days ?? lengthOf(o, today)) >= LONG_DAYS;
/** @type {(o: PageOffer) => number} */
const quarterTotal = o => yearly(o, usualAmount(o)) / 4;
/** @type {(o: PageOffer, today: string) => number} */
const wholeTotal = (o, today) => yearly(o, usualAmount(o)) * lengthOf(o, today) / YEAR;
// 只有幾天的優惠，一個月最多就是領完那幾天。
/** @type {(o: PageOffer, amount: number, today: string) => number} */
const monthly = (o, amount, today) => yearly(o, amount) * Math.min(YEAR / 12, lengthOf(o, today)) / YEAR;

// CP 值：同一段時間裡，每存 100 萬元領多少。用比例比，才不會因為建議金額大就排前面。
/** @type {(o: PageOffer, total: number) => number} */
const worth = (o, total) => total / usualAmount(o) * 1e6;

/** @type {(bank: PageBank, view: View) => PageOffer[]} */
const forView = (bank, view) => bank.offers.filter(o => o.audience !== (view === "new" ? "existing" : "new"));
// CP 值一樣時，不用做任務的排前面，再來是領得多的。
/** @type {(a: PageOffer, totalA: number, b: PageOffer, totalB: number) => number} */
const compare = (a, totalA, b, totalB) => Math.round(worth(b, totalB)) - Math.round(worth(a, totalA)) || +needsTask(a) - +needsTask(b) || totalB - totalA;
/** @type {(offers: PageOffer[], score: (o: PageOffer) => number) => PageOffer | null} */
const best = (offers, score) => offers.reduce((a, b) => (a && compare(a, score(a), b, score(b)) <= 0 ? a : b), null);

/** @type {(bank: PageBank, view: View, today: string) => PageOffer | null} */
function bestLong(bank, view, today) {
  return best(forView(bank, view).filter(o => isJoinable(o, today) && isLong(o, today)), quarterTotal);
}
/** @type {(bank: PageBank, view: View, today: string) => PageOffer | null} */
function bestShort(bank, view, today) {
  return best(forView(bank, view).filter(o => isJoinable(o, today) && !isLong(o, today)), o => wholeTotal(o, today));
}

/* 排名：一家一張。old 是舊戶也有的優惠（白卡片），gift 是新戶才有的（黃券）。 */
// 只看卡片上寫的利率，讀者看到的數字就是排名的依據。
/** @type {(a: PageOffer, b: PageOffer) => number} */
const byRate = (a, b) => topRate(b) - topRate(a) || +needsTask(a) - +needsTask(b) || usualAmount(b) - usualAmount(a);
// 要一直找新的人開戶才有的利率，不能算是舊戶就有。推薦只是其中一個選項的不在此限。
/** @type {(o: PageOffer) => boolean} */
const onlyByFriends = o => (o.tasks ?? []).some(task => /推薦/.test(task)) && !choiceOf(o.tasks);

/** @type {(bank: PageBank, view: View, today: string) => PageOffer | null} */
function bestGift(bank, view, today) {
  if (view !== "new") return null;
  return bank.offers.filter(o => o.audience === "new" && isJoinable(o, today))
    .sort(byRate)[0] ?? null;
}
// 舊戶利率要看新戶優惠結束的隔天還有沒有；銀行還沒公布到那時候，就看現在的。
/** @type {(bank: PageBank, gift: PageOffer | null, today: string) => PageOffer | null} */
function bestOld(bank, gift, today) {
  const on = day => bank.offers.filter(o => o.audience !== "new" && isJoinable(o, day) && !onlyByFriends(o)).sort(byRate)[0] ?? null;
  const last = gift && lastDay(gift, today);
  return last && on(isoOf(dayNumber(last) + 1)) || on(today);
}
// 現在什麼都沒有時，看最快開始的那一天，soon 就是那天。
/** @type {(bank: PageBank, view: View, today: string) => Row} */
function rowOf(bank, view, today) {
  const on = day => {
    const gift = bestGift(bank, view, day), old = bestOld(bank, gift, day);
    // 舊戶不做任務就有一樣好的利率時，新戶優惠不必特別拿出來。
    return { bank, old, gift: gift && old && !needsTask(old) && topRate(gift) <= topRate(old) ? null : gift };
  };
  const now = on(today);
  if (now.old || now.gift) return { ...now, soon: null };
  const starts = bank.offers.filter(o => isFuture(o, today) && !o.restricted && (view === "new" || o.audience !== "new")).map(o => o.start).sort();
  return starts.length ? { ...on(starts[0]), soon: starts[0] } : { ...now, soon: null };
}
// 先排舊戶利率高的，再排只有新戶優惠的；還沒開始的和現在沒有優惠的放最後。
/** @type {(banks: PageBank[], viewOf: (bank: PageBank) => View, today: string) => Row[]} */
function rank(banks, viewOf, today) {
  const group = row => row.soon ? 2 : row.old ? 0 : row.gift ? 1 : 3;
  return banks.map(bank => rowOf(bank, viewOf(bank), today)).sort((a, b) => group(a) - group(b)
    || (a.old && b.old ? byRate(a.old, b.old) : 0)
    || (a.gift && b.gift ? byRate(a.gift, b.gift) : 0));
}
// 決定要不要先收起來時，看兩個裡面比較好的那個。
/** @type {(row: Row) => PageOffer | null} */
const betterOf = ({ old, gift }) => gift && (!old || topRate(gift) > topRate(old)) ? gift : old;

// 按「投進」就放卡片上寫的方案：有黃券用黃券，沒有才用白卡片的。
/** @type {(bank: PageBank, view: View, today: string) => Saved} */
function putIn(bank, view, today) {
  const { old, gift, soon } = rowOf(bank, view, today);
  const o = soon ? null : gift ?? old;
  const stay = o ? o.audience !== "existing" : forView(bank, view).some(item => isFuture(item, today));
  // 有天數限制的先當作今天開始領，日期不對可以在存摺裡改。
  return { view: stay ? view : "existing", offer: o?.id ?? null, amount: null, start: o?.days ? today : null };
}

// 撲滿裡這一家還剩幾天；null 是不知道。填了開始日就從那天算起，不管活動是否已停止收件。
/** @type {(o: PageOffer, started: string | null | undefined, today: string) => number | null} */
function daysRemaining(o, started, today) {
  if (o.days && started) return daysUntil(finalDay(o, started), today);
  if (o.days) return null;
  return o.end ? daysUntil(o.end, today) : null;
}
/** @type {(o: PageOffer, started: string | null | undefined, today: string) => boolean} */
function isUsable(o, started, today) {
  if (o.days && started) return daysRemaining(o, started, today) >= 0;
  return isOpen(o, today);
}

// 新戶身分到哪一天：有天數的從開始日算，沒有的到活動結束；null 是不只限新戶，或不知道。
/** @type {(o: PageOffer, started: string | null | undefined) => string | null} */
function newUntil(o, started) {
  if (o.audience !== "new") return null;
  if (!o.days) return o.end;
  return started ? finalDay(o, started) : null;
}
// 新戶期過了，就算是舊戶。until 存在瀏覽器裡，銀行撤下那個優惠後也還記得。
/** @type {(saved: Saved | undefined, today: string) => boolean} */
const isGrown = (saved, today) => Boolean(saved?.view === "new" && saved.until && daysUntil(saved.until, today) < 0);

// 在這家是新戶還是舊戶。past 是記下來的舊戶名單：當過就一直是，帳戶拿出小豬也不會變回新戶。
/** @type {(id: string, saved: Saved | undefined, past: string[], today: string) => View} */
const standing = (id, saved, past, today) =>
  past.includes(id) || saved?.view === "existing" || isGrown(saved, today) ? "existing" : "new";

// 變成舊戶後能領什麼：只算不用做任務就有的，沒有就回傳 null，不替使用者猜。
/** @type {(bank: PageBank, today: string) => PageOffer | null} */
function afterNew(bank, today) {
  const easy = { ...bank, offers: bank.offers.filter(o => !needsTask(o)) };
  return bestLong(easy, "existing", today) ?? bestShort(easy, "existing", today);
}

// 瀏覽器裡的和舊版檔案裡的，用最後修改時間比較新的那份。
/** @type {(inBrowser: Kept, moved: Kept | null) => Kept} */
const newerRecord = (inBrowser, moved) => Number(moved?.at) > (Number(inBrowser.at) || 0) ? moved : inBrowser;

// 讀備份檔。格式不對就回傳 null，不拿來換掉現有的紀錄。
/** @type {(text: string) => Omit<Kept, "at"> | null} */
function readBackup(text) {
  const isMap = value => value !== null && typeof value === "object" && !Array.isArray(value);
  const isIds = value => Array.isArray(value) && value.every(id => typeof id === "string");
  const isAmount = value => value == null || (Number.isFinite(value) && value >= 0);
  let saved;
  try { saved = JSON.parse(text); } catch { return null; }
  if (!isMap(saved) || !isMap(saved.accounts) || !isIds(saved.past)) return null;
  if (!Object.values(saved.accounts).every(account => isMap(account) && isAmount(account.amount))) return null;
  const plan = saved.plan ?? null;
  if (plan !== null && !(isMap(plan) && isAmount(plan.total) && ["banks", "fresh", "open", "skip"].every(key => isIds(plan[key] ?? [])))) return null;
  return { accounts: saved.accounts, past: saved.past, plan };
}

/* 把一筆錢分到各家 */
// 這家可以拿來分的方案。已經在用的優先；其餘先看不用做任務的。taskToo 是 false 時，要做任務的一律不看。
/** @type {(bank: PageBank, view: View, held: PageOffer | null, today: string, taskToo?: boolean) => PageOffer[]} */
function splitChoices(bank, view, held, today, taskToo = true) {
  if (held) return [held];
  // 官網沒寫清楚，或引用還沒核對過的，不拿來建議別人放錢。
  const sure = bank.offers.filter(o => !o.unclear && !o.review);
  const pick = offers => {
    const some = { ...bank, offers };
    return [bestLong(some, view, today), bestShort(some, view, today)].filter(Boolean);
  };
  const easy = pick(sure.filter(o => !needsTask(o)));
  return easy.length || !taskToo ? easy : pick(sure);
}
/** @type {(puts: Puts, today: string) => number} */
const earnOf = (puts, today) => Object.values(puts).reduce((sum, { offer, amount }) => sum + monthly(offer, amount, today), 0);
const THOUSAND = 1e3;
const gcd = (a, b) => b ? gcd(b, a % b) : a;
// 把 total 分到 choices，開 0、1、2…… 家時各自最多能領多少。choices 是 [{id, offers, owned}]，一家只用一個方案。
// 最好的放法裡，最多只有一家沒有剛好放滿某一段（不然把錢從利率低的那段搬過去，會領更多）。
// 所以把「剛好放滿」的組合全部算過，再把剩下的錢試著放進每一家，一定找得到最好的。
/** @type {(total: number, choices: Choice[], today: string, most: number) => Split[]} */
function solveSplit(total, choices, today, most) {
  // 有零頭的上限收成整千，才好轉帳。
  const items = choices.map(c => ({
    id: c.id, opens: c.owned ? 0 : 1, full: [],
    offers: c.offers.map(offer => {
      const ends = offer.tiers.map(t => t.up_to && Math.floor((t.up_to + 1) / THOUSAND) * THOUSAND);
      const need = Math.ceil((offer.need ?? 0) / THOUSAND) * THOUSAND;
      return { offer, share: Math.min(YEAR / 12, lengthOf(offer, today)) / YEAR,
        // 超過最後的上限就沒有利息，不再多放。
        room: Math.max(ends.at(-1) ?? Infinity, need), ends: [...new Set([...ends, need])].filter(x => x && x <= total) };
    }),
  }));
  for (const item of items) item.full = item.offers.flatMap(({ offer, share, ends }) => ends.map(amount => ({ offer, amount, earn: yearly(offer, amount) * share })));
  const unit = items.flatMap(item => item.full).reduce((size, x) => gcd(size, x.amount), 0) || THOUSAND;
  const filled = items.reduce((sum, item) => sum + Math.max(0, ...item.full.map(x => x.amount)), 0);
  const width = Math.floor(Math.min(total, filled) / unit) + 1;
  // table[開幾家 × width + 放了幾份] 是最多能領多少；picks 記下選了哪個，最後才找得回來。
  const add = (table, item, picks) => {
    const next = table.slice();
    item.full.forEach(({ amount, earn }, i) => {
      const step = amount / unit;
      for (let k = item.opens; k <= most; k++) for (let n = step; n < width; n++) {
        const value = table[(k - item.opens) * width + n - step] + earn;
        if (value > next[k * width + n] + 1e-9) {
          next[k * width + n] = value;
          if (picks) picks[k * width + n] = i + 1;
        }
      }
    });
    return next;
  };
  const empty = new Float64Array((most + 1) * width).fill(-Infinity);
  empty[0] = 0;
  const best = Array.from({ length: most + 1 }, () => ({ earn: 0, last: null, offer: null, at: 0, from: -1 }));
  const settle = (table, last) => {
    const opens = last === null ? 0 : items[last].opens;
    for (let n = 0; n < width; n++) {
      const rest = total - n * unit;
      let more = 0, offer = null;
      if (last !== null) for (const x of items[last].offers) {
        const earn = rest > 0 && rest <= x.room ? yearly(x.offer, rest) * x.share : 0;
        if (earn > more) [more, offer] = [earn, x.offer];
      }
      if (last !== null && !offer) continue;
      for (let k = opens; k <= most; k++) {
        const earn = table[(k - opens) * width + n] + more;
        if (earn > best[k].earn + 1e-9) best[k] = { earn, last, offer, at: n, from: k - opens };
      }
    }
  };
  // 每一家輪流當「放剩下的錢」的那家；對半分著算，不必每次從頭來。
  const visit = (table, from, to) => {
    if (to - from === 1) {
      settle(table, from);
      settle(add(table, items[from]), null);
      return;
    }
    const middle = (from + to) >> 1;
    visit(items.slice(middle, to).reduce((t, item) => add(t, item), table), from, middle);
    visit(items.slice(from, middle).reduce((t, item) => add(t, item), table), middle, to);
  };
  if (items.length) visit(empty, 0, items.length);
  return best.map(({ earn, last, offer, at, from }) => {
    const puts = {};
    if (from >= 0) {
      const used = items.filter((_, i) => i !== last), picked = [];
      used.reduce((table, item) => {
        picked.push(new Uint8Array(table.length));
        return add(table, item, picked.at(-1));
      }, empty);
      for (let i = used.length - 1, k = from, n = at; i >= 0; i--) {
        const pick = used[i].full[picked[i][k * width + n] - 1];
        if (!pick) continue;
        puts[used[i].id] = { offer: pick.offer, amount: pick.amount };
        k -= used[i].opens;
        n -= pick.amount / unit;
      }
      if (last !== null) puts[items[last].id] = { offer, amount: total - at * unit };
    }
    return { puts, earn, left: total - Object.values(puts).reduce((sum, x) => sum + x.amount, 0) };
  });
}
// 不管要開幾家，領最多的分法。left 是放哪裡都沒有利息的錢。
/** @type {(total: number, choices: Choice[], today: string) => Omit<Split, "earn">} */
function splitMoney(total, choices, today) {
  const { puts, left } = solveSplit(total, choices.map(c => ({ ...c, owned: true })), today, 0)[0];
  return { puts, left };
}
// 開不同家數時，各自最划算的分法，由少到多。owned 是已經有的帳戶，不用再開，所以不算家數。
// 沒有人會為了放一筆錢開超過 8 家。
const MOST_OPENED = 8;
/** @type {(total: number, choices: Choice[], today: string) => SplitPlan[]} */
function splitPlans(total, choices, today) {
  const fresh = choices.filter(c => !c.owned);
  const list = solveSplit(total, choices, today, Math.min(MOST_OPENED, fresh.length))
    .map(plan => ({ ...plan, count: fresh.filter(c => plan.puts[c.id]).length })).filter(x => x.earn > 0);
  // 多開卻沒有多領到 1 元的不列。
  return list.filter((x, i) => !i || x.earn - Math.max(...list.slice(0, i).map(y => y.earn)) >= 1);
}
// 最好的答案：用最少的家數領到差不多最多的利息，再多開一家也多不到一成就停。
const WORTH = .1;
/** @type {(plans: SplitPlan[]) => SplitPlan | null} */
function bestAnswer(plans) {
  let at = 0;
  while (plans[at + 1] && plans[at + 1].earn >= plans[at].earn * (1 + WORTH)) at++;
  return plans[at] ?? null;
}
// 計算機螢幕上的字，單位是萬元：可以把幾筆錢加起來。
const MOST_WAN = 1e6;
const sumWan = text => Math.min(MOST_WAN, text.split("+").reduce((sum, part) => sum + (parseFloat(part) || 0), 0));
// 按一個鍵之後，螢幕上變成什麼。
/** @type {(text: string, key: string) => string} */
function pressKey(text, key) {
  if (key === "C") return "";
  if (key === "⌫") return text.slice(0, -1);
  if (key === "=") return sumWan(text) ? String(Math.round(sumWan(text) * 1e4) / 1e4) : "";
  const last = text.split("+").at(-1);
  if (key === "+") return last ? `${text}+` : text;
  if (key === ".") return last.includes(".") ? text : `${text}${last ? "" : "0"}.`;
  // 開頭的 0 沒有意義。
  if (last === "" || last === "0") return /^0+$/.test(key) ? `${text.slice(0, text.length - last.length)}0` : text.slice(0, text.length - last.length) + key;
  return last.length + key.length > 9 ? text : text + key;
}
// 信封裡露出幾張鈔票：一張 5 萬，最多 6 張。
const noteCount = amount => amount > 0 ? Math.min(6, Math.max(1, Math.round(amount / 5e4))) : 0;

// 小豬肚子裡的硬幣。顏色看這筆錢實際的年利率，lines 是金幣和銀幣的最低利率。
/** @type {(rate: number, lines: { gold: number; silver: number }) => Metal} */
const coinMetal = (rate, lines) => rate >= lines.gold ? "gold" : rate >= lines.silver ? "silver" : "copper";
// 還沒存錢時看最高利率；存超過上限或分段計息時，看平均下來是多少。
/** @type {(o: PageOffer, amount: number) => number} */
function realRate(o, amount) {
  return amount > 0 ? Math.round(yearly(o, amount) / amount * 1e5) / 1e3 : topRate(o);
}
// 大小看上限，像真的硬幣一樣只有四種。
const coinRadius = goal => goal <= 1e5 ? 17 : goal <= 3e5 ? 22 : goal <= 5e5 ? 27 : 33;
// 裡面的錢有多高（0 到 1）。有存錢就看得到，差一點沒存滿也看得出來。
const coinLevel = (amount, goal) => amount <= 0 ? 0 : amount >= goal ? 1 : Math.min(.88, Math.max(.14, amount / goal));

// 一家一枚；超過 most 枚時留下存最多的，其餘合成一枚（members 有好幾家）。
/** @type {(items: CoinItem[], most: number) => Coin[]} */
function pickCoins(items, most) {
  const one = item => ({ members: [item], amount: item.amount, goal: item.goal, r: coinRadius(item.goal) });
  if (items.length <= most) return items.map(one);
  const sorted = [...items].sort((a, b) => b.amount - a.amount);
  const rest = sorted.slice(most - 1);
  const sum = key => rest.reduce((total, item) => total + item[key], 0);
  return [...sorted.slice(0, most - 1).map(one), { members: rest, amount: sum("amount"), goal: sum("goal"), r: 22 }];
}

// 「誰幫你賺」的長條：領最多的排前面；超過 most 段時，其餘合成最後一段。沒有利息的不列。
function splitEarners(items, most) {
  const sorted = items.filter(item => Math.round(item.earn) > 0).sort((a, b) => b.earn - a.earn);
  const one = item => ({ ids: [item.id], earn: item.earn });
  if (sorted.length <= most) return sorted.map(one);
  const rest = sorted.slice(most - 1);
  return [...sorted.slice(0, most - 1).map(one), { ids: rest.map(item => item.id), earn: rest.reduce((sum, item) => sum + item.earn, 0) }];
}

// 把硬幣放進橢圓形的肚子：大的先沉到底，後面的找最低的空位；放不下就全部等比縮小。
/** @type {(radii: number[], belly: { x: number; y: number; rx: number; ry: number }) => { x: number; y: number; r: number }[]} */
function placeCoins(radii, { x: cx, y: cy, rx, ry }) {
  const order = radii.map((r, i) => ({ r, i })).sort((a, b) => b.r - a.r || a.i - b.i);
  const fits = (x, y, r) => {
    for (let k = 0; k < 20; k++) {
      const angle = k * Math.PI / 10;
      if (((x + r * Math.cos(angle) - cx) / rx) ** 2 + ((y + r * Math.sin(angle) - cy) / ry) ** 2 > 1) return false;
    }
    return true;
  };
  for (let scale = 1; scale > .1; scale *= .96) {
    const placed = [];
    for (const coin of order) {
      const r = coin.r * scale;
      let spot = null;
      for (let x = cx - rx + r; x <= cx + rx - r; x += 2) {
        for (let y = cy + ry - r; y >= cy - ry + r; y -= 2) {
          if (spot && y < spot.y) break;
          if (placed.some(p => Math.hypot(p.x - x, p.y - y) < p.r + r + 1) || !fits(x, y, r)) continue;
          if (!spot || y > spot.y || Math.abs(x - cx) < Math.abs(spot.x - cx)) spot = { x, y };
          break;
        }
      }
      if (!spot) break;
      placed.push({ ...spot, r, i: coin.i });
    }
    if (placed.length === order.length) return placed.sort((a, b) => a.i - b.i).map(({ x, y, r }) => ({ x, y, r }));
  }
  return [];
}

// 一年內的日期不寫年份，才放得進手機的卡片。
/** @type {(iso: string, today: string) => string} */
const shortDate = (iso, today) => {
  const [year, month, day] = iso.split("-").map(Number);
  return `${daysUntil(iso, today) >= 365 ? `${year}/` : ""}${month}/${day}`;
};
// 快到期或快截止的才寫日期。
const HURRY = 14;
/** @type {(iso: string | null, today: string) => boolean} */
const isNear = (iso, today) => Boolean(iso) && daysUntil(iso, today) <= HURRY;
// 標籤寫的字。代碼在資料裡（src/app/tags.py），字只寫在這裡。
/** @type {Record<Exclude<TagName, "ends" | "soon" | "kept">, string>} */
const TAG_TEXT = { new: "新戶", existing: "舊戶", task: "任務", restricted: "限身分", review: "待人工確認", unclear: "待確認" };
/** @type {(tag: TagName, text?: string) => Tag} */
const tagOf = (tag, text = TAG_TEXT[tag]) => ({ tag, text });
/** @param {Fact | null | false} fact @returns {fact is Fact} */
const isFact = fact => Boolean(fact);
/** @type {(iso: string, today: string) => Tag} */
const soonTag = (iso, today) => tagOf("soon", `${shortDate(iso, today)} 開始`);
/** @type {(iso: string, today: string) => Tag} */
const keptTag = (iso, today) => tagOf("kept", `${shortDate(iso, today)} 的資料`);
// 少了就會誤會那個利率的事：資料不可靠、要做任務。kept 是這次抓不到官網、沿用哪一天的資料。
// 其他的（給誰的、不做任務有多少、官網沒寫清楚的）打開卡片才看，卡片上不寫。
/** @type {(o: PageOffer, today: string, kept?: string | null) => (Tag | false)[]} */
const warnings = (o, today, kept = null) => [
  kept ? keptTag(kept, today) : o.tags.includes("review") ? tagOf("review") : o.audience === "unclear" && tagOf("unclear"),
  needsTask(o) && tagOf("task"),
];
/** @type {(o: PageOffer, soon: string | null, today: string, kept?: string | null) => Fact[]} */
function oldFacts(o, soon, today, kept = null) {
  const by = joinBy(o);
  /** @type {(Fact | null | false)[]} */
  const facts = [
    soon ? soonTag(soon, today) : stopAt(o) && roughWan(usualAmount(o)),
    ...warnings(o, today, kept),
    !soon && !isFuture(o, today) && (by ? isNear(by, today) && tagOf("ends", `${shortDate(by, today)} 前`) : isNear(o.end, today) && tagOf("ends", `到 ${shortDate(o.end, today)}`)),
  ];
  return facts.filter(isFact);
}
// 新戶優惠能領多久：滿兩個月用月，不然用天；官網寫到哪天結束就寫哪天。
/** @type {(o: PageOffer, today: string) => string | null} */
function giftLength(o, today) {
  const days = lengthOf(o, today);
  if (!o.days) return o.end ? `到 ${shortDate(o.end, today)}` : null;
  return days >= 58 ? `${Math.round(days / 30.4)} 個月` : `${days} 天`;
}
/** @type {(o: PageOffer, soon: string | null, today: string) => Fact[]} */
const giftFacts = (o, soon, today) => [tagOf("new"), giftLength(o, today), ...warnings(o, today),
  !soon && isNear(joinBy(o), today) && tagOf("ends", `${shortDate(joinBy(o), today)} 前加入`)].filter(isFact);

// 除了開戶和把錢放進指定的地方，還要多做事才拿得到利率。標籤由 src/app/tags.py 決定。
/** @type {(o: PageOffer) => boolean} */
const needsTask = o => o.tags.includes("task");

// 不到基準利率的（包括現在沒有優惠的），排名預設不顯示，利率用灰色。
/** @type {(o: PageOffer | null, line?: number) => boolean} */
const isWeak = (o, line = goodRate) => !o || topRate(o) < line;
// 排名預設顯示哪幾家：前幾家不弱的；全部都弱時照樣列出前幾家，不留空白。
/** @type {<T extends Shown>(rows: T[], most: number, line?: number) => T[]} */
function topRows(rows, most, line = goodRate) {
  const good = rows.filter(row => !isWeak(row.shown, line));
  return (good.length ? good : rows).slice(0, most);
}

// 收起來的那些怎麼稱呼：全都不到基準利率時說清楚，不然只寫還有幾家。
/** @type {(rest: Shown[], line?: number) => string} */
const restText = (rest, line = goodRate) =>
  rest.every(row => row.shown && isWeak(row.shown, line)) ? `不到 ${percent(line)}% 的 ${rest.length} 家` : `還有 ${rest.length} 家`;

// 建議存到多少：停在最後一段達到 line 的地方；整個方案都不到，就停在利率最高的那段。
// 沒有上限、越多越高，或上限大到一般人存不滿時，不建議金額，回傳 null。
const TOO_BIG = 5e6;
/** @type {(o: PageOffer, line?: number) => Stop | null} */
function stopAt(o, line = goodRate) {
  const best = o.tiers.findIndex(t => t.rate === topRate(o));
  if (!o.tiers[best].up_to) return null;
  const last = Math.max(best, o.tiers.findLastIndex(t => t.rate >= line && t.up_to));
  // 官網寫到 499,999 元，就是 50 萬元。
  const whole = n => n % 10 === 9 ? n + 1 : n;
  const parts = o.tiers.slice(0, last + 1).map((t, i) => ({
    from: i ? whole(o.tiers[i - 1].up_to) : 0, to: whole(t.up_to), rate: t.rate,
    tone: i === best ? "best" : t.rate >= line ? "good" : "low",
  }));
  // 銀行要求放更多錢才給優惠時，建議金額不能比它少；多放的錢照後面幾段的利率算，沒寫利率就是 null。
  for (let i = last + 1; parts.at(-1).to < (o.need ?? 0); i++) {
    const t = o.tiers[i];
    parts.push({ from: parts.at(-1).to, to: Math.min(o.need, t?.up_to ? whole(t.up_to) : o.need), rate: t?.rate ?? null, tone: "low" });
  }
  const amount = parts.at(-1).to;
  return amount > TOO_BIG ? null : { amount, parts };
}

// 點開卡片時先給人看的條件。重複的不寫：開戶本身不算要做的事；「哪段期間首次開戶」和加入期限是同一件事。
const plainOpening = task => /^(首次|線上)?開(立|戶)/.test(task) && !/並|子帳戶|口袋|推薦/.test(task);
/** @type {(o: PageOffer) => string[]} */
const mainTasks = o => (o.tasks ?? []).filter(task => !plainOpening(task));
// 「以下 5 選 1」：前面的是必做，後面的是選項。沒有這種寫法時回傳 null。
/** @type {(tasks: string[]) => { required: string[]; title: string; note: string; options: string[] } | null} */
function choiceOf(tasks) {
  const at = tasks.findIndex(task => /\d+ ?選 ?\d+/.test(task));
  if (at < 0) return null;
  const [, before, all, pick, after] = tasks[at].match(/^(.*?)(\d+) ?選 ?(\d+)(.*)$/);
  const note = [before.replace(/再完成|以下/g, ""), after.replace(/^[，（]|）$/g, "")].map(text => text.trim()).filter(Boolean).join("，");
  return { required: tasks.slice(0, at), title: `${all} 選 ${pick}`, note, options: tasks.slice(at + 1) };
}
/** @type {(o: PageOffer) => string | null} */
function mainRule(o) {
  if (!o.rule || o.restricted) return o.rule || null;
  if (o.audience === "new" && joinBy(o) && /首次(開立|開戶)[^，、]*$/.test(o.rule) && /^\d/.test(o.rule)) return null;
  if (o.audience === "all" && /(數位存款帳戶|自然人)$/.test(o.rule)) return null;
  return o.rule;
}

// 銀行常把同一個優惠分期辦。later 還沒開始，而且利率、上限、對象、可領多久、怎麼起算、要做的事都和 now 一樣，才算下一期。
/** @type {(o: PageOffer) => string} */
const sameTerms = o => JSON.stringify([o.tiers.map(t => [t.rate, t.up_to]), o.audience, Boolean(o.restricted), o.period ?? o.days ?? null, o.starts ?? null, o.ends ?? null, o.unclear ?? null, o.need ?? null, o.tasks ?? []]);
/** @type {(later: PageOffer, now: PageOffer, today: string) => boolean} */
const isNextRound = (later, now, today) => isFuture(later, today) && isOpen(now, today) && sameTerms(later) === sameTerms(now);

/* 優惠日曆 */
// 日曆的一個月，前後用隔壁月份的日子補滿，星期日排第一。固定 6 週，翻頁時高度才不會變。
const monthWeeks = month => {
  const { blanks, days } = monthDays(month);
  const first = dayNumber(days[0]) - blanks;
  return Array.from({ length: 42 }, (_, i) => isoOf(first + i));
};
// 這筆錢最後一天領得到高利率是哪天。有天數限制的從開始領那天算起，還沒填就不知道。
/** @type {(o: PageOffer, started: string | null | undefined) => string | null} */
const lastDay = (o, started) => !o.days ? o.end : started ? finalDay(o, started) : null;

// 日曆上的事，依日期排好：due 是自己的錢到期，join 是別家最後能加入的日子，start 是新優惠開始。
// deposits 是投進小豬的帳戶 [{id, date, amount}]，包括不知道哪天到期的。
/** @type {(banks: PageBank[], deposits: { id: string; date: string | null; amount: number }[], viewOf: (bank: PageBank) => View, today: string) => CalendarDay[]} */
function calendarEvents(banks, deposits, viewOf, today) {
  const days = new Map();
  const add = (date, kind, item) => {
    if (!date || daysUntil(date, today) < 0) return;
    if (!days.has(date)) days.set(date, { date, due: [], join: [], start: [] });
    const list = days.get(date)[kind];
    // 同一家同一天有好幾個方案時，只寫利率最高的。
    const same = list.findIndex(x => x.id === item.id);
    if (same < 0) list.push(item);
    else if (item.rate > list[same].rate) list[same] = item;
  };
  for (const { id, date, amount } of deposits) if (amount > 0) add(date, "due", { id, amount });
  const owned = new Set(deposits.map(x => x.id));
  for (const bank of banks) {
    for (const o of forView(bank, viewOf(bank)).filter(o => !o.restricted)) {
      const item = { id: bank.id, rate: topRate(o) };
      if (!owned.has(bank.id) && isJoinable(o, today)) add(joinBy(o), "join", item);
      if (isFuture(o, today)) add(o.start, "start", item);
    }
  }
  for (const day of days.values()) {
    day.due.sort((a, b) => b.amount - a.amount);
    for (const kind of ["join", "start"]) day[kind].sort((a, b) => b.rate - a.rate);
  }
  return [...days.values()].sort((a, b) => daysUntil(a.date, b.date));
}

// 清單順序：已到期、存超過、快到期的在前，再依每月領多少。
/** @type {(x: Pick<Jar, "usable" | "grown" | "cap" | "amount" | "left">, warnDays: number) => boolean} */
const needsCare = (x, warnDays) => !x.usable || Boolean(x.grown) || Boolean(x.cap && x.amount > x.cap) || (x.left !== null && x.left <= warnDays);
/** @type {(list: Jar[], warnDays: number) => Jar[]} */
const careFirst = (list, warnDays) => [...list].sort((a, b) => +needsCare(b, warnDays) - +needsCare(a, warnDays) || b.earn - a.earn);

const number = new Intl.NumberFormat("zh-TW", { maximumFractionDigits: 2 });
// 有零頭的金額（例如 38,888 元）照原樣寫，換成萬會失真。
/** @type {(amount: number) => string} */
const wan = amount => amount < 1e4 || amount % 100 ? `${number.format(amount)} 元`
  : amount >= 1e8 ? `${number.format(amount / 1e8)} 億元` : `${number.format(amount / 1e4)} 萬元`;
// 「−」「＋」一次 1 萬元；有零頭時先靠到整萬，最少到 0。
/** @type {(amount: number, by: number) => number} */
const stepAmount = (amount, by) => Math.max(0, (by > 0 ? Math.floor(amount / 1e4) + 1 : Math.ceil(amount / 1e4) - 1) * 1e4);

// 收合的卡片用的約略金額：38,888 元寫成 3.9 萬。
/** @type {(amount: number) => string} */
const roughWan = amount => amount < 1e4 ? wan(amount) : `${number.format(Math.round(amount / 1e3) / 10)} 萬`;
