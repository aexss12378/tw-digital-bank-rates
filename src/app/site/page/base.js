// 整頁共用的常數、今天的日期、銀行資料和建立元素的小工具。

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
const hasMouse = matchMedia("(hover: hover)");
// 帳戶名稱看不出是哪一家銀行時（例如 e財寶），要一起寫出來的銀行名稱；看得出來就不用寫。
/** @type {(bank: PageBank) => string | null} */
const bankNameOf = bank => bank.own_name && !bank.account.includes(bank.name) ? bank.name : null;

/** @type {(amount: number) => string} */
const yuan = amount => `${number.format(Math.round(amount))} 元`;
/** @type {(iso: string) => string} */
const slash = iso => iso.replaceAll("-", "/");
/** @type {(o: PageOffer) => string} */
const headline = o => `${o.tiers.length > 1 ? "最高 " : ""}${percent(topRate(o))}%`;
const AUDIENCE = { new: TAG_TEXT.new, existing: TAG_TEXT.existing, all: "新舊戶皆可", unclear: "適用對象待確認" };
// 方案的簡稱：給誰的、多少利率，例如「新戶 10%」。新舊戶都能用的只寫利率。
/** @type {(o: PageOffer) => Fact[]} */
const planFacts = o => [...(o.restricted ? [tagOf("restricted")] : o.audience === "all" ? [] : [tagOf(o.audience)]), `${percent(topRate(o))}%`];
/** @type {(o: PageOffer) => string} */
const planName = o => planFacts(o).map(fact => typeof fact === "string" ? fact : fact.text).join(" ");

/** @type {<K extends keyof HTMLElementTagNameMap>(tag: K, className?: string, ...children: (Node | string | null)[]) => HTMLElementTagNameMap[K]} */
function el(tag, className = "", ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children.filter(child => child !== null));
  return node;
}
/** @type {(tag: Tag) => HTMLElement} */
const makeTag = ({ tag, text }) => {
  // 期限前面有時鐘，手機上只留日期；電腦寫「到 12/31」「12/31 前加入」。
  const parts = tag === "ends" ? text.split(/([\d/]+)/) : [text];
  return el("span", `tag tag-${tag}`, ...parts.map((part, i) => part && (i % 2 || tag !== "ends" ? part : el("span", "wide", part))));
};
// 一件一件排在同一行：字和字中間用點隔開，標籤自己有底色，空一格就好。
/** @type {(facts: Fact[]) => (Node | string)[]} */
const showFacts = facts => facts.flatMap((fact, i) => [
  i && typeof fact === "string" && typeof facts[i - 1] === "string" ? el("i", "dot", "・") : i ? " " : "",
  typeof fact === "string" ? el("span", "", fact) : makeTag(fact)]);
const SVG = "http://www.w3.org/2000/svg";
/** @type {(tag: string, attributes: Record<string, string | number>, ...children: (Node | string)[]) => SVGElement} */
function svg(tag, attributes, ...children) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, String(value));
  node.append(...children);
  return node;
}
