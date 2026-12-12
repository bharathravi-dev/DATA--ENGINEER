# How to build an interactive SQL lesson

Every page in this folder teaches one markdown lesson from `../NN-*.md` as an interactive page. Follow this guide exactly so the lessons feel like one course.

## Who the reader is

A **fresher**, or an experienced person who has never worked with databases. They know only what earlier lessons taught. If a page would confuse them, it has failed, however clever it looks.

## Teaching rules

1. **One idea at a time.** Each section teaches one idea. Never show a concept before the section that teaches it. Never open with a big multi-concept tool.
2. **Simplest example first, then build up.** Start with a tiny FoodRun example (5–8 rows, 2–3 columns). Add one change per step.
3. **Plain words before terms.** Each section opens with a `.plain` box saying the idea in everyday words with a FoodRun example. A technical term is defined the first time it appears.
4. **Show, then let them try.** Each idea gets:
   - a small focused animation or interactive visual (the "figure"), driven by real FoodRun rows;
   - a runnable `FR.mount` box with a starter query (`Try it`);
   - where useful, a `.callout` with the common mistake.
5. **Experts still get depth, folded away.** Dialect differences (PostgreSQL, MySQL, SQL Server, Oracle, Spark, Snowflake, BigQuery), performance notes and edge cases go in `<details class="deeper">`. Cover *everything* in the markdown lesson; nothing from the notes is dropped, only placed in learning order.
6. **Close the loop.** End with:
   - a quick check (`FR.quiz`, 4–6 questions);
   - practice (`FR.practice`, 6–10 tasks from easy to harder, each with hint and reference solution);
   - a cheat sheet;
   - interview questions (folded);
   - lesson navigation (`FR.nav`).
7. **Flow of a page:** header → What you'll learn + Before this → Step 1…N (one idea each) → Put it together (optional bigger sandbox) → Quick check → Practice → Cheat sheet + interview questions → nav.
8. **Animations explain, never decorate.** One motion per action, readable when still, off under `prefers-reduced-motion`. Each animation is user-driven (button, step or slider), with a short caption.
9. **Words:** short sentences, second person, no hype, no emoji icons. Use ₹ for money. Names and data come from FoodRun only.

## Data: FoodRun

`foodrun.js` holds the made-up food-delivery app every lesson uses (compare it to Swiggy or Zomato in text only, never with their branding). Base tables:
- `restaurants` (6)
- `customers` (7)
- `delivery_partners` (5)
- `menu_items` (16)
- `orders` (12)
- `order_items` (25, the bridge table)

Read `FR.T` in `foodrun.js` for every column and row.

Tricky rows, built in on purpose:

| Row | Detail |
|---|---|
| Farhan | Has no orders |
| Green Bowl | Has no orders |
| Imran | Has no deliveries |
| Gita, Harish | NULL emails |
| Orders 105 (CANCELLED), 111 (PREPARING) | partner_id is NULL |
| Order 112 | OUT_FOR_DELIVERY |
| Tied prices | 249 ×2, 299 ×2, 149 ×2 |
| Orders 102, 108, 111 | 3 item lines each |

Extra tables a lesson can switch on (they survive Reset data). Call `FR.addSetup(FR.EXTRA.name)` **before** any `FR.mount` on the page:
- `FR.EXTRA.customer_updates`: a city change log with an exact duplicate and multiple versions (dedupe, latest-per-key, MERGE source).
- `FR.EXTRA.referrals`: adds `customers.referred_by`. Anil → Bhavna, Deepa; Deepa → Farhan; Bhavna → Gita. Use it for self joins and recursive CTEs.
- `FR.EXTRA.app_logins`: login dates with gaps (streaks).

Lessons may also `CREATE` their own temporary tables inside a try-it starter query. If a page always needs a table, use `FR.addSetup('CREATE TABLE ...; INSERT ...;')`.

The engine is SQLite 3.45 (sql.js), which supports:
- CTEs, recursive CTEs, window functions and frames;
- UPSERT (`INSERT ... ON CONFLICT DO UPDATE`), UNION / INTERSECT / EXCEPT;
- RIGHT and FULL JOIN;
- `strftime`, `date()`, `julianday()`.

It does **not** have MERGE, PIVOT, stored procedures, GRANT, real indexes-vs-scan timing at this size, or ILIKE. For those, show the standard SQL in a `<pre>` and say plainly that the playground can't run it. Run the SQLite equivalent where one exists. `EXPLAIN QUERY PLAN` works.

**Check every number you write against the data.** Run the queries in the browser (see Verify).

## The shared toolkit (`foodrun.js`, `theme.css`, `theme.js`)

- `FR.mount(el,{id,rows,sql,examples,autorun,keep})`: SQL editor + results. `id` must be unique on the site (use `lNN-name`). `examples:[{label,sql}]` shows chips. Returns `api` with `api.set(sql, runNow)`.
- `FR.practice(el,{id:'lNN',tasks:[{q,sol,ordered,h}]})`: numbered tasks checked against `sol`. Comparison ignores column names; row order is ignored unless `ordered:true`. Make `q` say exactly which columns to return.
- `FR.quiz(el,{qs:[{q,opts,a,why,code?}]})`: multiple-choice quick check. `a` is the index of the right option. Use `code` for a snippet.
- `FR.query(sql)` returns a Promise of `{columns, values}` from the live database. Use it to drive visuals with real results when needed. `FR.T.name.rows` / `FR.rowsOf('orders')` give data synchronously without the engine.
- `FR.nav(el,'NN')`: previous / next lesson links.
- `FR.esc(text)`: escape before putting any data into HTML.
- Shared CSS classes in `theme.css`:
  - layout and intro: `.band`, `.band.alt`, `.in`, `.lesson-intro`, `.learn`, `.before`, `.step-no`, `.split`
  - figures and boxes: `.figure` + `.cap`, `.plain`, `.callout` (`.tip`), `details.deeper`, `.try`
  - tables and recap: `.tbl-wrap` > `table.tbl` (`td.n` for numbers), `.cheat`, `.kw`, `.btn`, `.btn.pri`
- Colours: only the CSS variables `--bg`, `--ink`, `--mut`, `--line`, `--line2`, `--pan`, `--card`, `--acc` (fills, with dark text `#1f1a12` on it), `--acc-ink` (accent text and lines), `--bad`. No other saturated colours except soft data-series colours written as `light-dark()` pairs. No full-width saturated bands, no heavy black outlines, no condensed or display fonts.

## Technical rules

- Start from `_template.html`: same head, header, footer and script order. Write lesson-specific CSS under the marked line.
- One inline `<script>` at the end wrapped in `{ }`, after `<script src="foodrun.js">`. No other libraries.
- Works at 360–500px wide with no sideways page scroll: wide tables in `.tbl-wrap`, `min-width:0`, wrapping rows, 44px touch targets. Light and dark both readable.
- SVG drawn at pixel size uses a named ResizeObserver. Prefer HTML rows and cards for table-like visuals.
- No `alert`, `confirm` or `prompt`; no remote images; escape injected data.
- Budget: roughly 700–1200 lines. Finish everything; no TODOs.

## Verify before you report

Put temporary files in the scratchpad folder you were given. Never run downloaded code with node.

1. Extract the inline script and run `node --check` on it.
2. Make a temp copy that adds a hook. After about 6 seconds the hook should:
   - run every practice task's `sol` through `FR.query` and report any SQL errors;
   - set `document.title` to the error count plus `innerWidth` / `scrollWidth`.

   Run it with headless Chrome and `--dump-dom`:
   `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --allow-file-access-from-files --virtual-time-budget=12000 --window-size=1400,1000 --dump-dom file://...`
3. Take screenshots at `--window-size=1400,1100` and `500,1400` (headless minimum width is 500), in light and in dark (add `data-theme="dark"` to `<html>` in a temp copy). Look at them with Read and fix problems once.
4. Report:
   - file path;
   - sections, each in one line;
   - anything you could not do;
   - any SQL in the notes that SQLite can't run and how you handled it.

## Lessons learned from the first batch (read these too)

- Ligatures are switched off centrally in theme.css and foodrun.js, so you don't need your own fix. `<>` and `>=` show as typed.
- In this SQLite build, `MOD()`, `TRUNC()` and `REGEXP` are missing; use `%` and `CAST`, and show regex as read-only code. `ROUND(x,-3)` does not round to thousands. Divide by zero returns NULL (no error).
- SQLite is lenient where other databases raise errors: it accepts a SELECT alias in WHERE, and a bare non-grouped column with GROUP BY. Say so plainly whenever the notes describe these errors.
- Headless Chrome stops screenshots at 16000px. Screenshot the lower half by hiding the earlier sections in a temp copy.
- Number columns in result tables are right-aligned with their headers. Keep your own visual tables consistent with that.
- The bar is lessons 04–07 in this folder: read one of them (e.g. 06-aggregations-group-by.html) to match the depth, tone and structure.
- Fixed in foodrun.js on 2026-12-06: a zero-row SELECT now shows "0 rows returned", and a comment-only editor shows "Nothing to run yet". You no longer need workarounds for zero-row examples.
- Links between pages: never hard-code a claude.ai artifact URL or a local file name. Use `FR.nav(el,'NN')` for prev/next, and `FR.lessonHref(FR.LESSONS.find(l=>l[0]==='08'))` when the text links to another lesson. Opened from disk, these resolve to the local .html files; published, to the cloud artifacts. Any leftover artifact link is rewritten to the local file automatically when the page runs locally.
- Part 5 pages (15, 16, 18, 19) keep the same look, toolkit and tone, but their shape follows their purpose: a pattern lesson, an exercise workbook, a flashcard deck, a checklist. Save a reader's progress with localStorage inside try/catch, using a key that starts with 'fr-'.
- This SQLite build's printf stops at 16 significant digits: printf('%.17f',0.1+0.2) prints 0.30000000000000000. Show float error with printf('%.3e',0.1+0.2-0.3) instead.
