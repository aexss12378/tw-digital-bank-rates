// 存摺：每個帳戶一行，改金額、換方案、選開戶日。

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
