// 優惠日曆和點開日期的泡泡。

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
