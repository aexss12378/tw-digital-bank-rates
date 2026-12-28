// 網頁程式自己用的型別。銀行優惠的欄位在 page-data.d.ts，那份由 Python 的定義產生。

type View = "new" | "existing";
type Metal = "gold" | "silver" | "copper";
/** 存在瀏覽器裡的一個帳戶。舊版存的可能少幾欄。 */
interface Saved { view: View; offer?: string | null; amount: number | null; start?: string | null; until?: string | null }
interface Plan { total: number | null; banks: string[]; fresh: string[]; open: string[]; skip: string[] }
type Accounts = Record<string, Saved>;
interface Kept { at: number; accounts: Accounts | null; past: string[] | null; plan: Partial<Plan> | null }

// 卡片上的一件事：一般的字，或一個標籤。OfferTag 是資料裡的代碼，其他的跟今天日期有關，由網頁當天決定。
type TagName = PageOffer["tags"][number] | "ends" | "soon" | "kept" | "unclear";
type Tag = { tag: TagName; text: string };
type Fact = string | Tag;
interface Row { bank: PageBank; old: PageOffer | null; gift: PageOffer | null; soon: string | null }
interface Shown { shown: PageOffer | null }
interface Choice { id: string; offers: PageOffer[]; owned?: boolean }
type Puts = Record<string, { offer: PageOffer; amount: number }>;
interface Split { puts: Puts; earn: number; left: number }
interface SplitPlan extends Split { count: number }
interface StopPart { from: number; to: number; rate: number | null; tone: string }
interface Stop { amount: number; parts: StopPart[] }
interface CoinItem { id: string; amount: number; goal: number; metal: Metal }
interface Coin { members: CoinItem[]; amount: number; goal: number; r: number }
interface CalendarDay { date: string; due: { id: string; amount: number }[]; join: { id: string; rate: number }[]; start: { id: string; rate: number }[] }
/** 撲滿裡這一家現在的狀況。 */
interface Jar {
  bank: PageBank; o: PageOffer | null; usable: boolean; amount: number; cap: number | null; grown: boolean;
  earn: number; goal: number; left: number | null; metal: Metal;
}
interface CoinNode { node: SVGElement; members: string[]; spot: { x: number; y: number; r: number } }
interface Layout { key: string; spots: { x: number; y: number; r: number }[] }
interface Backup { handle: FileSystemFileHandle; at: number | null; when?: string }

/** 舊版搬過來的紀錄，在 move.js 裡；平常沒有這個檔案。 */
declare const MOVED: Kept | undefined;
// 只有部分瀏覽器有的功能，TypeScript 沒有內建。
declare function showSaveFilePicker(options: object): Promise<FileSystemFileHandle>;
interface FileSystemHandle {
  queryPermission(options: object): Promise<PermissionState>;
  requestPermission(options: object): Promise<PermissionState>;
}
// 自己建立的元素一定找得到，所以不檢查 null；找錯名稱由打開網頁的測試抓。
interface ParentNode { querySelector(selectors: string): any }
// 事件的 target 實際上都是網頁元素。
interface EventTarget { closest(selectors: string): any; readonly dataset: DOMStringMap; value: any; files: any }
interface Node { contains(other: EventTarget | null): boolean }
interface HTMLLIElement { fillMore(): void }
interface HTMLButtonElement { ids: string[] }
