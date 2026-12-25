// 利息、天數與分區的計算。不碰畫面，所以可以單獨測試。
const LONG_DAYS = 90;
const EXAMPLE = 300000;
const YEAR = 365;
// 利率到這裡以上才值得繼續存；網頁會換成設定檔裡金幣的標準。
let goodRate = 2;

const dayNumber = iso => {
  const [year, month, day] = iso.split("-").map(Number);
  return Date.UTC(year, month - 1, day) / 864e5;
};
// 今天到某一天還有幾天；0 是今天，負數是已經過了。
const daysUntil = (iso, today) => dayNumber(iso) - dayNumber(today);

// 小日曆的一個月，星期日排第一；blanks 是 1 號前面空幾格。
const monthDays = month => {
  const [year, number] = month.split("-").map(Number);
  const count = new Date(Date.UTC(year, number, 0)).getUTCDate();
  return {
    blanks: new Date(Date.UTC(year, number - 1, 1)).getUTCDay(),
    days: Array.from({ length: count }, (_, i) => `${month}-${String(i + 1).padStart(2, "0")}`),
  };
};
const moveMonth = (month, by) => {
  const [year, number] = month.split("-").map(Number);
  return new Date(Date.UTC(year, number - 1 + by, 1)).toISOString().slice(0, 7);
};

const isEnded = (o, today) => Boolean(o.end) && daysUntil(o.end, today) < 0;
const isFuture = (o, today) => Boolean(o.start) && daysUntil(o.start, today) > 0;
const isOpen = (o, today) => !isEnded(o, today) && !isFuture(o, today);
// 來得及加入，而且一般人都能用，才排名次。
const isJoinable = (o, today) => isOpen(o, today) && !o.restricted && !(o.join_by && daysUntil(o.join_by, today) < 0);

const topRate = o => Math.max(...o.tiers.map(t => t.rate));
const capOf = o => o.tiers.at(-1).up_to;
// 投硬幣和試算都用建議存的金額；沒有建議時（沒有上限，或上限大到存不滿）用 30 萬元舉例。
const usualAmount = o => stopAt(o)?.amount ?? Math.max(EXAMPLE, o.need ?? 0);

// 分段累進：每一段利率只適用落在那一段裡的錢。
// need 是銀行要求至少放多少錢；沒放到就拿不到優惠，只算沒有上限的那段（牌告利率）。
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
const lengthOf = (o, today) => o.days ?? (o.end ? daysUntil(o.end, today) + 1 : Infinity);
// 有天數限制的優惠，活動截止日其實是最晚加入的日子。
const joinBy = o => o.join_by ?? (o.days ? o.end : null);
const isLong = (o, today) => lengthOf(o, today) >= LONG_DAYS;
const quarterTotal = o => yearly(o, usualAmount(o)) / 4;
const wholeTotal = (o, today) => yearly(o, usualAmount(o)) * lengthOf(o, today) / YEAR;
// 只有幾天的優惠，一個月最多就是領完那幾天。
const monthly = (o, amount, today) => yearly(o, amount) * Math.min(YEAR / 12, lengthOf(o, today)) / YEAR;

// CP 值：同一段時間裡，每存 100 萬元領多少。用比例比，才不會因為建議金額大就排前面。
const worth = (o, total) => total / usualAmount(o) * 1e6;

const forView = (bank, view) => bank.offers.filter(o => o.audience !== (view === "new" ? "existing" : "new"));
// CP 值一樣時，不用做任務的排前面，再來是領得多的。
const compare = (a, totalA, b, totalB) => Math.round(worth(b, totalB)) - Math.round(worth(a, totalA)) || needsTask(a) - needsTask(b) || totalB - totalA;
const best = (offers, score) => offers.reduce((a, b) => (a && compare(a, score(a), b, score(b)) <= 0 ? a : b), null);

function bestLong(bank, view, today) {
  return best(forView(bank, view).filter(o => isJoinable(o, today) && isLong(o, today)), quarterTotal);
}
function bestShort(bank, view, today) {
  return best(forView(bank, view).filter(o => isJoinable(o, today) && !isLong(o, today)), o => wholeTotal(o, today));
}

// 按哪張卡片的硬幣，就放那張卡片上的方案，卡片才會留在原位。這家沒有、也不會有新戶方案時，才改看舊戶的。
function putIn(bank, zone, view, today) {
  const o = (zone === "long" ? bestLong : bestShort)(bank, view, today);
  const stay = o || forView(bank, view).some(item => isFuture(item, today));
  // 有天數限制的先當作今天開始領，日期不對可以在存摺裡改。
  return { view: stay ? view : "existing", offer: o?.id ?? null, amount: null, start: o?.days ? today : null };
}

// 分成兩區並各自排序；兩區都排不進去的銀行放在第一區最後，offer 是 null。
function rank(banks, viewOf, today) {
  const long = [], short = [], rest = [];
  for (const bank of banks) {
    const l = bestLong(bank, viewOf(bank), today);
    const s = bestShort(bank, viewOf(bank), today);
    if (l) long.push({ bank, offer: l, total: quarterTotal(l) });
    // 利率沒有比長期的高，就不必再列一次短期。
    if (s && !(l && topRate(l) >= topRate(s))) short.push({ bank, offer: s, total: wholeTotal(s, today) });
    if (!l && !s) rest.push({ bank, offer: null, total: 0 });
  }
  const byTotal = (a, b) => compare(a.offer, a.total, b.offer, b.total);
  return { long: [...long.sort(byTotal), ...rest], short: short.sort(byTotal) };
}

// 撲滿裡這一家還剩幾天；null 是不知道。填了開始日就從那天算起，不管活動是否已停止收件。
function daysRemaining(o, started, today) {
  if (o.days && started) return daysUntil(started, today) + o.days - 1;
  if (o.days) return null;
  return o.end ? daysUntil(o.end, today) : null;
}
function isUsable(o, started, today) {
  if (o.days && started) return daysRemaining(o, started, today) >= 0;
  return isOpen(o, today);
}

// 新戶身分到哪一天：有天數的從開始日算，沒有的到活動結束；null 是不只限新戶，或不知道。
function newUntil(o, started) {
  if (o.audience !== "new") return null;
  if (!o.days) return o.end;
  return started ? new Date((dayNumber(started) + o.days - 1) * 864e5).toISOString().slice(0, 10) : null;
}
// 新戶期過了，就算是舊戶。until 存在瀏覽器裡，銀行撤下那個優惠後也還記得。
const isGrown = (saved, today) => Boolean(saved?.view === "new" && saved.until && daysUntil(saved.until, today) < 0);

// 在這家是新戶還是舊戶。past 是記下來的舊戶名單：當過就一直是，帳戶拿出小豬也不會變回新戶。
const standing = (id, saved, past, today) =>
  past.includes(id) || saved?.view === "existing" || isGrown(saved, today) ? "existing" : "new";

// 變成舊戶後能領什麼：只算不用做任務就有的，沒有就回傳 null，不替使用者猜。
function afterNew(bank, today) {
  const easy = { ...bank, offers: bank.offers.filter(o => !needsTask(o)) };
  return bestLong(easy, "existing", today) ?? bestShort(easy, "existing", today);
}

/* 把一筆錢分到各家 */
// 這家可以拿來分的方案。已經在用的優先；其餘先看不用做任務的。taskToo 是 false 時，要做任務的一律不看。
function splitChoices(bank, view, held, today, taskToo = true) {
  if (held) return [held];
  const pick = offers => {
    const some = { ...bank, offers };
    return [bestLong(some, view, today), bestShort(some, view, today)].filter(Boolean);
  };
  const easy = pick(bank.offers.filter(o => !needsTask(o)));
  return easy.length || !taskToo ? easy : pick(bank.offers);
}
// 每次都把錢放到平均每一元領最多的地方，放滿那一段再找下一個。一家只用一個方案。
// choices 是 [{id, offers}]，回傳 {puts: {id: {offer, amount}}, left}；left 是放哪裡都沒有利息的錢。
function splitMoney(total, choices, today) {
  const puts = {};
  let left = total;
  while (left > 0) {
    let top = null;
    for (const { id, offers } of choices) {
      const now = puts[id]?.amount ?? 0;
      for (const o of puts[id] ? [puts[id].offer] : offers) {
        const base = now ? monthly(o, now, today) : 0;
        // 只要比每一段的終點；有零頭的上限收成整千，才好轉帳。
        const steps = o.tiers.map(t => t.up_to && Math.floor((t.up_to + 1) / 1e3) * 1e3);
        // 超過最後的上限就沒有利息，不再多放。
        const most = Math.max(steps.at(-1) ?? Infinity, o.need ?? 0);
        const ends = [...steps, o.need, Math.min(now + left, most)];
        for (const end of ends) {
          if (!end || end <= now || end > now + left) continue;
          const each = (monthly(o, end, today) - base) / (end - now);
          if (each > 0 && (!top || each > top.each + 1e-12)) top = { id, offer: o, amount: end, each, add: end - now };
        }
      }
    }
    if (!top) break;
    puts[top.id] = { offer: top.offer, amount: top.amount };
    left -= top.add;
  }
  return { puts, left };
}
// 開不同家數時，各自最划算的分法，由少到多。owned 是已經有的帳戶，不用再開，所以不算家數。
function splitPlans(total, choices, today) {
  const run = opened => {
    const list = choices.filter(c => c.owned || opened.includes(c));
    const { puts, left } = splitMoney(total, list, today);
    const used = opened.filter(c => puts[c.id]);
    return { count: used.length, opened: used, puts, left, earn: Object.values(puts).reduce((sum, { offer, amount }) => sum + monthly(offer, amount, today), 0) };
  };
  const most = run(choices.filter(c => !c.owned));
  const plans = new Map();
  const keep = plan => { if (!(plans.get(plan.count)?.earn >= plan.earn)) plans.set(plan.count, plan); };
  const bestOf = (list, next) => list.map(next).reduce((x, y) => (x && x.earn >= y.earn ? x : y), null);
  // 從全部開始，每次拿掉影響最小的一家；再從頭每次加上幫助最大的一家。同樣家數取領得多的。
  for (let now = most; now; now = now.count ? bestOf(now.opened, c => run(now.opened.filter(x => x !== c))) : null) keep(now);
  for (let now = run([]); now && now.count < most.count;) {
    keep(now);
    const more = bestOf(choices.filter(c => !c.owned && !now.opened.includes(c)), c => run([...now.opened, c]));
    if (!more || more.count <= now.count) break;
    now = more;
  }
  const list = [...plans.values()].filter(x => x.earn > 0).sort((x, y) => x.count - y.count);
  // 多開卻沒有多領到 1 元的不列。
  return list.filter((x, i) => !i || x.earn - Math.max(...list.slice(0, i).map(y => y.earn)) >= 1);
}
// 給人選的現成答案：最省事、剛剛好、領最多；一樣的不重複。再多開一家，利息多不到一成就停，是剛剛好。
const WORTH = .1;
function readyAnswers(plans) {
  if (!plans.length) return [];
  let at = 0;
  while (plans[at + 1] && plans[at + 1].earn >= plans[at].earn * (1 + WORTH)) at++;
  const last = plans.length - 1;
  return [at > 0 && { way: "least", ...plans[0] }, { way: "right", ...plans[at] }, at < last && { way: "most", ...plans[last] }].filter(Boolean);
}
// 計算機螢幕上的字，單位是萬元：可以把幾筆錢加起來。
const MOST_WAN = 1e6;
const sumWan = text => Math.min(MOST_WAN, text.split("+").reduce((sum, part) => sum + (parseFloat(part) || 0), 0));
// 按一個鍵之後，螢幕上變成什麼。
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
const coinMetal = (rate, lines) => rate >= lines.gold ? "gold" : rate >= lines.silver ? "silver" : "copper";
// 還沒存錢時看最高利率；存超過上限或分段計息時，看平均下來是多少。
function realRate(o, amount) {
  return amount > 0 ? Math.round(yearly(o, amount) / amount * 1e5) / 1e3 : topRate(o);
}
// 大小看上限，像真的硬幣一樣只有四種。
const coinRadius = goal => goal <= 1e5 ? 17 : goal <= 3e5 ? 22 : goal <= 5e5 ? 27 : 33;
// 裡面的錢有多高（0 到 1）。有存錢就看得到，差一點沒存滿也看得出來。
const coinLevel = (amount, goal) => amount <= 0 ? 0 : amount >= goal ? 1 : Math.min(.88, Math.max(.14, amount / goal));

// 一家一枚；超過 most 枚時留下存最多的，其餘合成一枚（members 有好幾家）。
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

// 卡片上只寫會影響要不要選的事：誰能用、到什麼時候。新舊戶都能用就不必寫。
// 一年內的日期不寫年份，才放得進手機的卡片。
const shortDate = (iso, today) => {
  const [year, month, day] = iso.split("-").map(Number);
  return `${daysUntil(iso, today) >= 365 ? `${year}/` : ""}${month}/${day}`;
};
// 只限新戶或舊戶的，標在銀行圖示角落；都能用就不標。
const onlyFor = o => ({ new: "新戶", existing: "舊戶" })[o.audience] ?? null;
const keyFacts = (o, today) => [
  o.audience === "unclear" && "適用對象待確認",
  // 一年後才截止加入，現在不必趕，點開才寫。
  joinBy(o) ? daysUntil(joinBy(o), today) < 365 && `${shortDate(joinBy(o), today)} 前加入` : o.end && `到 ${shortDate(o.end, today)}`,
].filter(Boolean);

// 除了開戶和把錢放進指定的地方，還要多做事才拿得到利率。
const needsTask = o => (o.tasks ?? []).some(task => /推薦/.test(task) || !/開立|開戶|會員$|存入口袋|轉入.*子帳戶$/.test(task));

// 建議存到多少：停在最後一段達到 line 的地方；整個方案都不到，就停在利率最高的那段。
// 沒有上限、越多越高，或上限大到一般人存不滿時，不建議金額，回傳 null。
const TOO_BIG = 5e6;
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
const mainTasks = o => (o.tasks ?? []).filter(task => !plainOpening(task));
// 「以下 5 選 1」：前面的是必做，後面的是選項。沒有這種寫法時回傳 null。
function choiceOf(tasks) {
  const at = tasks.findIndex(task => /\d+ ?選 ?\d+/.test(task));
  if (at < 0) return null;
  const [, before, all, pick, after] = tasks[at].match(/^(.*?)(\d+) ?選 ?(\d+)(.*)$/);
  const note = [before.replace(/再完成|以下/g, ""), after.replace(/^[，（]|）$/g, "")].map(text => text.trim()).filter(Boolean).join("，");
  return { required: tasks.slice(0, at), title: `${all} 選 ${pick}`, note, options: tasks.slice(at + 1) };
}
function mainRule(o) {
  if (!o.rule || o.restricted) return o.rule || null;
  if (o.audience === "new" && joinBy(o) && /首次(開立|開戶)[^，、]*$/.test(o.rule) && /^\d/.test(o.rule)) return null;
  if (o.audience === "all" && /(數位存款帳戶|自然人)$/.test(o.rule)) return null;
  return o.rule;
}

// 銀行常把同一個優惠分期辦。later 還沒開始，而且利率、上限、對象、可領多久、要做的事都和 now 一樣，才算下一期。
const sameTerms = o => JSON.stringify([o.tiers.map(t => [t.rate, t.up_to]), o.audience, Boolean(o.restricted), o.period ?? o.days ?? null, o.need ?? null, o.tasks ?? []]);
const isNextRound = (later, now, today) => isFuture(later, today) && isOpen(now, today) && sameTerms(later) === sameTerms(now);

/* 優惠日曆 */
const isoOf = n => new Date(n * 864e5).toISOString().slice(0, 10);
// 日曆的一個月，前後用隔壁月份的日子補滿，星期日排第一。固定 6 週，翻頁時高度才不會變。
const monthWeeks = month => {
  const { blanks, days } = monthDays(month);
  const first = dayNumber(days[0]) - blanks;
  return Array.from({ length: 42 }, (_, i) => isoOf(first + i));
};
// 這筆錢最後一天領得到高利率是哪天。有天數限制的從開始領那天算起，還沒填就不知道。
const lastDay = (o, started) => !o.days ? o.end : started ? isoOf(dayNumber(started) + o.days - 1) : null;

// 日曆上的事，依日期排好：due 是自己的錢到期，join 是別家最後能加入的日子，start 是新優惠開始。
// deposits 是投進小豬的帳戶 [{id, date, amount}]，包括不知道哪天到期的。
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
const needsCare = (x, warnDays) => !x.usable || Boolean(x.grown) || Boolean(x.cap && x.amount > x.cap) || (x.left !== null && x.left <= warnDays);
const careFirst = (list, warnDays) => [...list].sort((a, b) => needsCare(b, warnDays) - needsCare(a, warnDays) || b.earn - a.earn);

const number = new Intl.NumberFormat("zh-TW", { maximumFractionDigits: 2 });
// 有零頭的金額（例如 38,888 元）照原樣寫，換成萬會失真。
const wan = amount => amount < 1e4 || amount % 100 ? `${number.format(amount)} 元`
  : amount >= 1e8 ? `${number.format(amount / 1e8)} 億元` : `${number.format(amount / 1e4)} 萬元`;
// 「−」「＋」一次 1 萬元；有零頭時先靠到整萬，最少到 0。
const stepAmount = (amount, by) => Math.max(0, (by > 0 ? Math.floor(amount / 1e4) + 1 : Math.ceil(amount / 1e4) - 1) * 1e4);

// 收合的卡片用的約略金額：38,888 元寫成 3.9 萬。
const roughWan = amount => amount < 1e4 ? wan(amount) : `${number.format(Math.round(amount / 1e3) / 10)} 萬`;
