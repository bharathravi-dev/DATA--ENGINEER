# How to build an interactive Python lesson

Every page in this folder turns one markdown lesson from `../NN-*.md` into an interactive page. The course is the same as the SQL chapter (`../../chapter-01-sql/interactive/`): same look, same FoodRun app, same teaching rules. Only the engine is different: real Python (Pyodide) running in the browser. Follow this guide exactly so both chapters feel like one course.

## Who the reader is

The reader is a **fresher**, or an experienced person who has never written Python. They may have done the SQL chapter, but assume no programming. They know only what earlier lessons taught. If a page would confuse them, it has failed, however clever it looks.

## Teaching rules

1. **One idea at a time.**
   - Each section teaches one idea.
   - Never use a concept before the section that teaches it. For example, lesson 02 cannot use a `for` loop, and lesson 03 cannot use a dict comprehension before dicts are taught.
   - Never open with a big multi-concept tool.
2. **Simplest example first, then build up.**
   - Start with a tiny FoodRun example: two or three lines of code, a few values.
   - Add one change per step.
3. **Plain words before terms.**
   - Each section opens with a `.plain` box that says the idea in everyday words, with a FoodRun example.
   - Define a technical term the first time it appears.
4. **Show, then let them try.** Each idea gets:
   - a small, focused animation or interactive visual (the "figure"). Python suits pictures of state, for example:
     - variables as labelled boxes;
     - a list as numbered slots;
     - a loop stepping through rows;
     - a dict as key → value cards;
     - the call stack;
     - a generator handing out one value at a time;
     - a retry timeline;
     - a DataFrame before and after;
   - a runnable `PY.mount` box with starter code (`Try it`);
   - where useful, a `.callout` with the common mistake. In Python, show the actual error message they will see.
5. **Experts still get depth, folded away.**
   - Put these in `<details class="deeper">`:
     - version notes (3.10 / 3.11 / 3.12);
     - performance notes and internals;
     - edge cases;
     - "In PySpark" notes;
     - real-world tooling (uv, ruff, mypy, Airflow).
   - Cover *everything* in the markdown lesson. Nothing from the notes is dropped, only placed in learning order.
6. **Close the loop.** End the page with:
   - a quick check (`PY.quiz`, 4–6 questions; reading-the-output questions work well);
   - practice (`PY.practice`, 6–10 tasks from easy to harder, each with a hint and a reference solution);
   - a cheat sheet;
   - interview questions (folded);
   - lesson navigation (`PY.nav`).
7. **Flow of a page:**
   1. Header.
   2. What you'll learn + Before this.
   3. Step 1…N, one idea each.
   4. Put it together (optional bigger sandbox).
   5. Quick check.
   6. Practice.
   7. Cheat sheet + interview questions.
   8. Nav.
8. **Animations explain, never decorate.**
   - One motion per action, readable when still, and off under `prefers-reduced-motion`.
   - Each animation is user-driven (a button, a step or a slider) and has a short caption.
   - Stepping through code line by line, with the current line highlighted and the variables shown beside it, is the strongest Python visual. Use it where the notes explain *how* code runs.
9. **Words:**
   - Short sentences, second person, no hype, no emoji icons.
   - Use ₹ for money. Names and data come from FoodRun only.
   - Python output in the text must be what the code really prints (see Verify).

## Data: FoodRun, in Python

The data is the same made-up food-delivery app as the SQL chapter. Compare it to Swiggy or Zomato in text only, never with their branding. `pyrun.js` provides three things.

### 1. The `foodrun` module (clean data)

| What | Use it for |
|---|---|
| `from foodrun import orders, customers, restaurants, menu_items, order_items, delivery_partners` | Each table is a **list of dicts**, one dict per row. Columns are the SQL chapter's columns (read `PY.T` in `pyrun.js`). `is_*` columns are `True`/`False`, and missing values are `None`. |
| `from foodrun import show` | `show(rows, n=None)` prints a list of dicts as a neat table. |
| `from foodrun import TABLES` | A dict of name → rows. |
| `from foodrun import make_db` | `make_db(path="data/foodrun.db")` builds the six tables in SQLite and returns the path (lesson 14). |

Tricky rows carried over from the SQL chapter:
- Farhan and Green Bowl have no orders.
- Gita and Harish have no email (`None`).
- Orders 105 and 111 have `partner_id` `None`.
- There are tied prices.

Before lessons 04 (lists) and 07 (dicts), give literal small lists in the starter code instead of importing tables of dicts. Show `from foodrun import orders` only once lists and dicts are taught.

### 2. Messy practice files in `data/` (the working folder is `/home/pyodide`)

Read `FILES` and `FILES_ABOUT` in `pyrun.js` for the exact contents.

| File | Contents |
|---|---|
| `data/orders.csv` | 14 rows with real-world mess:<br>• mixed-case status and a trailing space (102, 103, 104)<br>• `05/03/2026` date (107)<br>• exact duplicate (108)<br>• `32O` amount (110)<br>• blank amount (111)<br>• unknown customer 99 (113) |
| `data/menu.csv` | 16 dishes, clean. |
| `data/customers.json` | Nested addresses, with missing keys and `null`s. |
| `data/events.jsonl` | 11 events, out of order. Line 8 is broken JSON. |
| `data/app.log` | INFO/WARNING/ERROR lines with key=value fields. |
| `data/api/orders_page_1.json` … `_3.json` | Saved API pages. |

Readers can write files. **Reset files** puts `data/` back. Pass `files:true` to `PY.mount` to show that button on boxes that write files.

The markdown notes use their own generic practice data (`../practice-data/`, products/orders 1–12). **Translate every example to FoodRun** (orders 101–113, rupee amounts, dishes, restaurants). Then run it and write down the real output. Never copy outputs from the notes.

### 3. A pretend web API for `requests` (lessons 13, 17, 18)

`import requests` gives a small fake of the requests library that answers `https://api.foodrun.test/v1`. Any other host raises `requests.exceptions.ConnectionError`. Endpoints:

| Call | What comes back |
|---|---|
| `GET /orders?page=&per_page=&status=` | `{"data":[...], "page", "per_page", "total", "next"}`. Pages of 5 by default; `next` is `None` on the last page. |
| `GET /orders/<id>` | One order, or 404. |
| `GET /restaurants` | The restaurant list. |
| `GET /secure/orders` | 401 unless `headers={"Authorization": "Bearer foodrun-demo-token"}`. |
| `GET /flaky/...` | 503 twice, then 200. The counter resets each run. |
| `GET /limited/...` | 429 with a `Retry-After: 1` header. |
| `GET /slow/...` | Raises `requests.exceptions.Timeout` when `timeout` < 3. |
| `POST /orders` (json=...) | 201 with `order_id` 113. |

`Response` has `status_code`, `ok`, `json()`, `text`, `headers`, `url` and `raise_for_status()`. `requests.Session()` works too. Say plainly on the page that the API is a practice stand-in and that the same code works against real APIs.

### What the engine can and can't do

The engine is Python 3.12 (Pyodide 0.26).

**Works:**
- The whole standard library: csv, json, re, datetime, zoneinfo, collections, itertools, functools, dataclasses, abc, typing, logging, pathlib, gzip, sqlite3, argparse (pass a list to `parse_args([...])`), unittest, timeit and cProfile.
- `input()`: give answers with `stdin:['Anil']` on the box or example.
- `await` at the top level. `asyncio.run(main())` is replaced by a clear message telling the reader to write `await main()`; say so in lesson 17.
- pandas, numpy and pytest load on first import. They take several seconds, and the box shows progress. Set `timeout:60000` on boxes that import pandas.

**Doesn't work:**
- Threads and processes (`threading`, `concurrent.futures`, `multiprocessing`) can't run in parallel in the browser.
- No real network.
- No pip and no terminal.
- No pyarrow. Parquet does work through pandas + fastparquet (lesson 07 step 15); give such boxes `timeout:120000`.
- No `subprocess`.
- No real environment variables, except that `os.environ` can be set in code.

For those, show the code in a `<pre>` and say plainly that the page can't run it. Run the closest thing that does work, for example `asyncio` with `asyncio.sleep` to show concurrency.

- Terminal commands (`python -m venv`, `pip install`, `pytest -q`, `ruff check`) always go in a `<pre>` styled as a terminal, with their typical output, never in a runnable box.
- To show pytest, write the test file with `open(...).write(...)` and run `import pytest; pytest.main(["-q", "test_x.py"])` in the box. Test this before you rely on it.

**Each run starts fresh.** Variables don't carry over between runs or boxes, so every starter must be complete on its own. Files in `data/` do carry over until Reset files.

## The shared toolkit (`pyrun.js`, `theme.css`, `theme.js`)

### `PY.mount(el, {...})` — editor + Run code / Stop + output

Output shows printed text, stderr in a muted colour, the value of a last bare expression (like a REPL), and errors with a hint and a folded traceback. Options:

| Option | Meaning |
|---|---|
| `id` | Must be unique on the site. Use `pNN-name`. The code is remembered per id. |
| `code` | The starter code. |
| `rows` | Editor height. |
| `examples:[{label,code,stdin}]` | Chips that load and run code. |
| `stdin:[...]` | Answers for `input()`. |
| `files:true` | Shows the Reset files button. |
| `autorun:false` | Don't run on load. The default is to run. Use `autorun:false` on every box after the first two, so pages don't run 15 programs at load. |
| `timeout` (ms, default 15000) | Longer runs are stopped. The worker restarts, and the next run reloads Python. |
| `keep:false` | Don't restore the saved code. |
| `challenge:{sol,test}` | Adds a check. |

Returns `api`, with `api.set(code, runNow)` and `api.run()`.

### `PY.practice(el, {id:'pNN', tasks:[...]})` — numbered tasks with Hint / Show answer / Next

Each task is `{q, starter, sol, test, h, stdin, html}`. A task is checked one of two ways:
- with `test`: Python assertions run after the reader's code in the same namespace. Example: `test:"assert total == 5723, 'total should be 5723'"`. The assertion message is shown to the reader, so make it helpful. Use this when the task asks for a variable or a function: test the function with a few inputs, including an edge case.
- without `test`: the reader's printed output must equal the printed output of `sol`, ignoring trailing spaces. Make `q` say exactly what to print and in what format.

Make `starter` a skeleton with comments, never the answer. Solved tasks are saved under `pyx-pNN`.

### Other helpers

| Helper | What it does |
|---|---|
| `PY.quiz(el,{qs:[{q,opts,a,why,code?}]})` | Multiple-choice quick check. `a` is the index of the right option. `code` shows a snippet ("What does this print?"). |
| `PY.run(code,{stdin,check,timeout})` | A Promise of `{ok, out:[[stream,text]...], value, error}`. Use it to drive a figure from real Python when needed. `PY.stdoutOf(result)` joins the printed text. |
| `PY.T.name.rows` / `PY.rowsOf('orders')` | Data in JS, synchronously, for figures. Same rows as the Python module. Booleans are 0/1 here. |
| `PY.FILES['data/orders.csv']` | File text in JS, for figures that show a file. |
| `PY.nav(el,'NN')` | Previous / All lessons / Python playground / next. |
| `PY.lessonHref(PY.LESSONS.find(l=>l[0]==='07'))` | Link to another lesson. Never hard-code a URL or file name. Opened from disk this resolves to the local .html file; published, to the cloud artifact. |
| `PY.href(PY.SQL_HOME[0],PY.SQL_HOME[1])` | Links to the SQL chapter. |
| `PY.esc(text)` | Escape before putting any data into HTML. |

### Shared CSS in `theme.css`

The same classes as the SQL chapter:

| Group | Classes |
|---|---|
| Layout and intro | `.band`, `.band.alt`, `.in`, `.lesson-intro`, `.learn`, `.before`, `.step-no`, `.split` |
| Figures and boxes | `.figure` + `.cap`, `.plain`, `.callout` (`.tip`), `details.deeper`, `.try` |
| Tables and recap | `.tbl-wrap` > `table.tbl` (`td.n` for numbers), `.cheat`, `.kw`, `.btn`, `.btn.pri` |

Add `pre.term` for terminal commands (style it in the lesson CSS: same `--pan` background, a `$ ` prompt in `--mut`).

### Colours

- Use only the CSS variables `--bg`, `--ink`, `--mut`, `--line`, `--line2`, `--pan`, `--card`, `--acc` (for fills, with dark text `#1f1a12` on it), `--acc-ink` (accent text and lines) and `--bad`.
- No other saturated colours, except soft data-series colours written as `light-dark()` pairs.
- No full-width saturated bands, no heavy black outlines, no condensed or display fonts.
- Static code samples in `<pre>` may use soft syntax colours: keywords in `--acc-ink`, strings and comments in `--mut`. Keep it light.

## Technical rules

- Start from `_template.html`: same head, header, footer and script order. Write lesson-specific CSS under the marked line.
- One inline `<script>` at the end, wrapped in `{ }`, after `<script src="pyrun.js">`. No other libraries.
- Python code inside JS strings: use template literals (backticks). Watch for `${` and backslashes: `\n` inside Python strings must be written `\\n` in a JS template literal. Never put a plain `'` inside a single-quoted JS string; use `’` in prose or escape it. Run `node --check` on the extracted script.
- Works at 360–500px wide with no sideways page scroll: wide tables in `.tbl-wrap`, `min-width:0`, wrapping rows, 44px touch targets. Light and dark both readable.
- SVG drawn at pixel size uses a named ResizeObserver. Prefer HTML rows and cards for table-like visuals.
- No `alert`, `confirm` or `prompt`; no remote images; escape injected data.
- Budget: roughly 700–1200 lines. Finish everything; no TODOs.

## Verify before you report

Put temporary files in the scratchpad folder you were given. Never run downloaded code with node.

1. Extract the inline script and run `node --check` on it.
2. **Run every snippet for real.** The driver `/private/tmp/claude-502/s/801058215531/scratchpad/cdp.mjs` runs headless Chrome in real time (Pyodide needs real time, so `--virtual-time-budget` does not work):

   ```
   node /private/tmp/claude-502/s/801058215531/scratchpad/cdp.mjs <file-url> "<done JS expr>" "<result JS expr>" [timeoutSec] [width] [height] [screenshot.png]
   ```

   Make a temp copy of the page in your scratchpad, with `<script src>` pointing at the absolute `file://` path of `pyrun.js`. Add a hook that:
   - runs every practice task's `sol`, then its `test` (or compares stdout for output tasks), and every Try-it starter, through `PY.run`, one after another;
   - collects failures;
   - sets `window.DONE = 'errors=N ...details... iw=' + innerWidth + ' sw=' + document.documentElement.scrollWidth`.

   Run it with the done expression `window.DONE` and the result expression `window.DONE`. The first run downloads Pyodide (about 10 s) and pandas (more). Use a 240 s timeout.
3. Check every output you quote in the prose and every quiz answer against a real run.
4. Take screenshots with the same driver at 1400×1100 and 500×1400 (passing the png path as the last argument captures the full page up to 16000px), in light and in dark (add `data-theme="dark"` to `<html>` in a temp copy). Look at them with Read and fix problems once. Hide earlier sections in a temp copy to see the lower half of long pages.
5. Report:
   - the file path;
   - the sections, one line each;
   - anything you could not do;
   - any code in the notes the browser can't run and how you handled it.

## Reference pages

- **Look and depth:** read `../../chapter-01-sql/interactive/06-aggregations-group-by.html` to match the depth, tone, structure and figure style. Your page has the same skeleton, with `PY.*` in place of `FR.*`.
- **Engine:** read `pyrun.js` from the top for `T`, `FILES`, `REQUESTS_PY` and the `mount` options.

## Lessons learned from the first batch (read these too)

- **Ligatures in figures.** A `font:` shorthand in your figure CSS resets the theme's no-ligature rule, so `>=` turns into `≥`. Add `font-variant-ligatures:none` to any rule that sets `font:` on code.
- **Phone layout and captions.**
  - Captions must not say "on the right": on phones, the side column sits below.
  - Shared output panels inside figures may wrap; the `PY.mount` output keeps lines and scrolls sideways.
- **Steppers.** A line-by-line stepper (code on the left, Variables and Printed boxes beside it, with Back / Next step / Play / Start again and "step k of n") is the house style for showing how code runs. Lesson 03 (`03-control-flow-and-comprehensions.html`) is the reference implementation: copy its look rather than inventing a new one.
- **Length.** A lesson with many ideas may run past 1,200 lines. That is fine, as long as every step is still one idea.
- **Later-lesson code.** Code that needs later lessons (functions before 05, dicts before 04, classes before 09) goes in a Go deeper box as plain `<pre>`, with a pointer to the lesson that teaches it.
- **Second batch (06–10).**
  - The browser Python is a 32-bit build: `sys.getsizeof` and similar numbers are about half what a 64-bit laptop prints. Quote the real output and say so.
  - Error numbers can differ from a computer's (for example, "File exists" is Errno 20 here, Errno 17 on macOS/Linux). Say so where you show one.
  - Logging writes to stderr. To compare prose outputs of logging code, the verify hook must compare stderr too.
  - Cheat-sheet code in `.cheat` cards: `theme.css` can override lesson rules, so use an id selector to stop wrapping.
  - Lesson links in the prose (`a[data-l]`) use the accent colour, not browser blue, and lose their `href` until that lesson has a cloud URL.
- **Time zones.** `pyrun.js` loads the `tzdata` package whenever code mentions `zoneinfo` (the browser has no system zone files). No page-level workaround needed.
- **pandas pages.** Imported modules stay loaded between runs, so `pd.set_option(...)` or `pd.options.mode.copy_on_write = True` in one box leaks into every later box. Use `with pd.option_context(...):` instead. This Python prints like an 80-column terminal, so wide frames hide middle columns with `...`. `to_parquet`/`read_parquet` need an explicit `import fastparquet`.
- **Parallel verify runs.** `cdp.mjs` picks a random debugging port; two agents can collide and read each other's page. Check that the hook result names your own box ids (`pNN-...`).
- **Publishing.** Add `<meta name="claude:search" content="...">` right after `<title>`. The server refuses a raw U+FFFD character (�) in HTML: write it as `&#xFFFD;`. Published titles follow "Python NN: Title In Title Case".
