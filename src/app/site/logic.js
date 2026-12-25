// 利息、天數與分區的計算。不碰畫面，所以可以單獨測試。
const LONG_DAYS = 90;
const EXAMPLE = 300000;
const BIG_CAP = 1000000;
const YEAR = 365;

const dayNumber = iso => {
  const [year, month, day] = iso.split("-").map(Number);
  return Date.UTC(year, month - 1, day) / 864e5;
};
// 今天到某一天還有幾天；0 是今天，負數是已經過了。
const daysUntil = (iso, today) => dayNumber(iso) - dayNumber(today);

const isEnded = (o, today) => Boolean(o.end) && daysUntil(o.end, today) < 0;
const isFuture = (o, today) => Boolean(o.start) && daysUntil(o.start, today) > 0;
const isOpen = (o, today) => !isEnded(o, today) && !isFuture(o, today);
// 來得及加入，而且一般人都能用，才排名次。
const isJoinable = (o, today) => isOpen(o, today) && !o.restricted && !(o.join_by && daysUntil(o.join_by, today) < 0);

const topRate = o => Math.max(...o.tiers.map(t => t.rate));
const capOf = o => o.tiers.at(-1).up_to;
// 上限很大或沒有上限時，很少人會以存滿為目標，改用 30 萬元舉例。
const usualAmount = o => {
  const cap = capOf(o);
  return cap && cap <= BIG_CAP ? cap : EXAMPLE;
};

// 分段累進：每一段利率只適用落在那一段裡的錢。
function yearly(o, amount) {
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
const quarterTotal = o => yearly(o, EXAMPLE) / 4;
const wholeTotal = (o, today) => yearly(o, usualAmount(o)) * lengthOf(o, today) / YEAR;
// 只有幾天的優惠，一個月最多就是領完那幾天。
const monthly = (o, amount, today) => yearly(o, amount) * Math.min(YEAR / 12, lengthOf(o, today)) / YEAR;

const forView = (bank, view) => bank.offers.filter(o => o.audience !== (view === "new" ? "existing" : "new"));
const best = (offers, score) => offers.reduce((a, b) => (a && score(a) >= score(b) ? a : b), null);

function bestLong(bank, view, today) {
  return best(forView(bank, view).filter(o => isJoinable(o, today) && isLong(o, today)), quarterTotal);
}
function bestShort(bank, view, today) {
  return best(forView(bank, view).filter(o => isJoinable(o, today) && !isLong(o, today)), o => wholeTotal(o, today));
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
  const byTotal = (a, b) => b.total - a.total;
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
