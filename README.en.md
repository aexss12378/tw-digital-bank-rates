# Taiwan Digital Bank Savings Rates

[繁體中文](README.md) | English

Use the AI agent you already have (an assistant that can read and write files and run commands, such as Claude Code, Codex, OpenCode or Gemini CLI) to collect savings offers from Taiwan's digital banks and see which one pays the most. Everything runs on your own computer.

- **Ranking**: offers are split into "high rate lasts 3 months or more" and "high rate lasts under 3 months", so a high rate that lasts only a few days never tops the main list.
- **Piggy bank**: drop in the accounts you have to see roughly how much you earn each month and which offers end soon.
- **Rates you can actually get**: accounts you already have are calculated with existing-customer rates.

No API key is needed. It uses your own agent and its plan. Your accounts and amounts stay in your browser.

The web page itself is in Traditional Chinese only.

## Getting started

Install [uv](https://docs.astral.sh/uv/) (it installs and runs Python) and any AI agent.

1. Download this project and open your agent in the project folder.
2. Tell it:

   > Update the rates

The agent downloads the bank pages, reads the offers, has the quotes checked and opens the ranking page. Say it again whenever you want the latest rates. Pages that have not changed are not read again.

Claude Code is the only agent tested from start to finish so far. Others that can read and write files and run commands should work, but have not been fully tested.

If your agent does something else, paste this:

> Read `AGENTS.md` in this project and follow its steps for updating the rates. When you finish, open the page and tell me the top three banks and any banks you could not read.

## Can I trust the data?

An AI reads the pages, so every rate, limit and date must come with a quote from the original. The program then checks that the quote is really on the bank's page and that the numbers match. Anything that fails is marked on the page as needing a manual check.

The program cannot check meaning. It will not notice if the AI missed a condition, or took a new-customer offer for an existing-customer one. Check the bank's own page before you move money.

## Banks covered

Richart, DAWHO, O-Bank, Bankee, iLEO, LINE Bank, Rakuten International Commercial Bank and NEXT Bank.

Only official pages that can be read without logging in are used. Offer pages sometimes move; your agent will tell you when one cannot be read. To add a bank, ask your agent to follow the "新增銀行" (adding a bank) section in `AGENTS.md`.

## Commands

Your agent runs these for you, but you can also run them yourself:

| Command | What it does |
|---|---|
| `uv run rates prepare` | Downloads the pages and lists the files for the agent to read |
| `uv run rates finish` | Checks what the agent read and builds the page |
| `uv run rates open` | Opens the page |

## License

The code is under the [MIT License](LICENSE). The bank icons in `src/app/site/icons/` are not covered; they belong to the banks. The page uses the [Huninn](https://github.com/justfont/Huninn) font by justfont, under the [SIL Open Font License](src/app/site/fonts/OFL.txt).

## Disclaimer

This project is not affiliated with any bank. Trademarks belong to their owners. Rates can change at any time, and the banks' own announcements are final. Nothing here is investment or financial advice.
