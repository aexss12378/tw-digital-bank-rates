// 手機分頁、各個按鈕，最後第一次畫出整頁。一定要放在最後。

/* 手機的底部分頁。電腦上全部都看得到，切換只影響手機。 */
const phone = matchMedia("(max-width: 700px)");
/** @type {Record<string, number>} */
const scrolled = {};
/** @type {(tab: string) => void} */
function setTab(tab) {
  const before = document.body.dataset.tab;
  if (tab !== before) scrolled[before] = scrollY;
  document.body.dataset.tab = tab;
  for (const button of $("tabs").querySelectorAll("button")) {
    if (button.dataset.go === tab) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  if (tab === "mine") $("tabs").querySelector("[data-go=mine]").classList.remove("news");
  if (!phone.matches) return;
  // 下次打開會回到排名，所以瀏覽器只能記住在排名捲到哪裡，不能把別頁的位置套上去。
  // 剛打開時不改，不然瀏覽器會馬上捲到上次在別頁的位置。
  if (tab !== before) history.scrollRestoration = tab === "rank" ? "auto" : "manual";
  if (tab === "split" && !splitOpen) { splitOpen = true; renderSplit(); }
  // 再按一次同一個分頁就回到最上面；換回來時停在原本看到的地方。
  scrollTo({ top: tab === before ? 0 : scrolled[tab] ?? 0, behavior: "instant" });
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
  $("split-pick").addEventListener("click", () => { picking = !picking; renderSplit(); });
  $("split-more-all").addEventListener("click", () => { allExtras = true; renderSplit(); });
  $("split-group").addEventListener("click", () => choose($("split-more-title"), "加入了", () => { plan.open = [...$("split-group").ids]; }));
  document.addEventListener("click", event => {
    const to = event.target.closest("[data-go]");
    if (to) setTab(to.dataset.go);
  });
  $("agenda-back").addEventListener("click", () => turnAgenda(-1));
  $("agenda-next").addEventListener("click", () => turnAgenda(1));
  $("undo-old").addEventListener("click", () => swap());
  $("undo-button").addEventListener("click", () => {
    $("undo").hidden = true;
    undo();
  });
  $("more-banks").addEventListener("click", () => { expanded = true; renderRanking(); });
  renderRanking();
  renderJars();
  // 手機每次打開都先看排名，不管有沒有帳戶、上次停在哪一頁。
  setTab("rank");
}
