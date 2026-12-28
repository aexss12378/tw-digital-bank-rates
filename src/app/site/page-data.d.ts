// 由 tests/test_page_types.py 產生，不要手動改。

interface PageTier {
  rate: number;
  up_to: number | null;
}

interface PageOffer {
  id: string;
  label: string | null;
  audience: "new" | "existing" | "all" | "unclear";
  tiers: PageTier[];
  start: string | null;
  end: string | null;
  join_by: string | null;
  restricted: boolean;
  days: number | null;
  starts: "joined" | "next_day" | "next_workday" | "next_month_1st" | "next_month_21st" | "month_21st" | "cutoff_18th" | null;
  ends: "days" | "months" | "next_month_20th" | "next_month_end" | null;
  unclear: string | null;
  period: string | null;
  need: number | null;
  rule: string | null;
  tasks: string[];
  review: boolean;
  tags: ("new" | "existing" | "task" | "restricted" | "review")[];
  url: string;
  quote: string | null;
  checked: string;
  calendar: string | null;
}

interface PageBank {
  id: string;
  name: string;
  account: string;
  own_name: boolean;
  icon: string | null;
  kept: string | null;
  offers: PageOffer[];
}

interface PageElements {
  "total": HTMLElement;
  "deposited": HTMLElement;
  "earners": HTMLElement;
  "pig": SVGSVGElement;
  "pig-back": SVGElement;
  "piglet": SVGElement;
  "gold": SVGElement;
  "pig-art": SVGElement;
  "coins": SVGElement;
  "falling": SVGElement;
  "no-jars": HTMLElement;
  "jars": HTMLElement;
  "jar-list": HTMLElement;
  "more-jars": HTMLButtonElement;
  "auto-backup": HTMLButtonElement;
  "agenda": HTMLElement;
  "agenda-title": HTMLElement;
  "agenda-soon": HTMLElement;
  "agenda-back": HTMLButtonElement;
  "agenda-next": HTMLButtonElement;
  "agenda-days": HTMLElement;
  "split": HTMLElement;
  "calc": HTMLElement;
  "split-total": HTMLInputElement;
  "keys": HTMLElement;
  "split-haves": HTMLElement;
  "split-pick": HTMLButtonElement;
  "spares": HTMLElement;
  "split-line": HTMLElement;
  "split-when": HTMLElement;
  "split-homes": HTMLElement;
  "split-earn": HTMLElement;
  "split-left": HTMLElement;
  "split-apply": HTMLButtonElement;
  "envelopes": HTMLElement;
  "split-hint": HTMLElement;
  "split-more": HTMLElement;
  "split-more-title": HTMLElement;
  "split-extras": HTMLElement;
  "split-more-all": HTMLButtonElement;
  "split-group": HTMLButtonElement;
  "ranking": HTMLElement;
  "ranking-title": HTMLElement;
  "more-banks": HTMLButtonElement;
  "said": HTMLElement;
  "belly": SVGElement;
  "round": SVGElement;
  "above-slot": SVGElement;
  "undo": HTMLElement;
  "undo-text": HTMLElement;
  "undo-total": HTMLElement;
  "undo-old": HTMLButtonElement;
  "undo-button": HTMLButtonElement;
  "backup": HTMLButtonElement;
  "restore": HTMLButtonElement;
  "backup-file": HTMLInputElement;
  "clear": HTMLButtonElement;
  "calc-open": HTMLButtonElement;
  "calc-shows": SVGElement;
  "tabs": HTMLElement;
  "unsaved": HTMLElement;
  "data": HTMLElement;
}
