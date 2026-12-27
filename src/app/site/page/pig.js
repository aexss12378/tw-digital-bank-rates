// 小豬撲滿：裡面的硬幣、每月利息的長條、投硬幣的動畫。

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

/* 存錢 */
let shownTotal = 0, goalTotal = 0, counting = 0;

// 存錢時等硬幣落進肚子，金額才往上跳。
/** @type {(target: number) => void} */
function showTotal(target) {
  const write = value => {
    shownTotal = value;
    $("total").textContent = number.format(value);
    $("undo-total").textContent = `每月 ${number.format(value)} 元`;
    $("undo-total").classList.toggle("long", value >= 1e5);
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
