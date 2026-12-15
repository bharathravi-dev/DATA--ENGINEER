/* PyRun: real Python (Pyodide) in the browser for the Python lessons.
   Same FoodRun app as the SQL chapter: the data is importable as `foodrun`,
   messy practice files live in data/, and a pretend web API answers `requests`.
   Python runs in a Web Worker, so a loop that never ends can be stopped.
   Pages define the CSS variables --bg --ink --mut --line --line2 --pan --card --acc --acc-ink --bad. */
(function(){
"use strict";
const T={
  restaurants:{about:'Restaurants listed on the app',cols:[
    ['restaurant_id','INT','PK'],['restaurant_name','VARCHAR(60)','NN'],['cuisine','VARCHAR(30)'],['city','VARCHAR(30)'],['rating','DECIMAL(2,1)'],['is_pure_veg','BOOLEAN']],
    rows:[[1,'Biryani Junction','Biryani','Hyderabad',4.4,0],[2,'Udupi Upahar','South Indian','Bangalore',4.6,1],[3,'Punjab Dhaba','North Indian','Bangalore',4.1,0],[4,'Slice Street','Pizza','Mumbai',3.9,0],[5,'Chennai Tiffins','South Indian','Chennai',4.5,1],[6,'Green Bowl','Salads','Mumbai',4.2,1]]},
  customers:{about:'People who order food',cols:[
    ['customer_id','INT','PK'],['customer_name','VARCHAR(50)','NN'],['email','VARCHAR(80)'],['city','VARCHAR(30)'],['signup_date','DATE']],
    rows:[[1,'Anil','anil@mail.com','Bangalore','2025-11-01'],[2,'Bhavna','bhavna@mail.com','Mumbai','2025-12-15'],[3,'Chetan','chetan@mail.com','Chennai','2026-01-07'],[4,'Deepa','deepa@mail.com','Bangalore','2026-01-20'],[5,'Farhan','farhan@mail.com','Hyderabad','2026-02-20'],[6,'Gita',null,'Mumbai','2026-02-02'],[7,'Harish',null,'Hyderabad','2026-03-01']]},
  delivery_partners:{about:'Riders who carry the food',cols:[
    ['partner_id','INT','PK'],['partner_name','VARCHAR(50)','NN'],['vehicle','VARCHAR(20)'],['city','VARCHAR(30)'],['joined_date','DATE']],
    rows:[[1,'Ramesh','Bike','Bangalore','2024-06-01'],[2,'Sana','Scooter','Mumbai','2025-01-15'],[3,'Vijay','Bike','Chennai','2025-03-10'],[4,'Kiran','Bike','Hyderabad','2025-08-01'],[5,'Imran','Cycle','Bangalore','2026-03-01']]},
  menu_items:{about:'Dishes each restaurant sells',cols:[
    ['item_id','INT','PK'],['restaurant_id','INT','FK:restaurants.restaurant_id'],['item_name','VARCHAR(60)','NN'],['category','VARCHAR(20)'],['price','DECIMAL(8,2)'],['is_veg','BOOLEAN']],
    rows:[[1,1,'Chicken Dum Biryani','Main',299,0],[2,1,'Veg Biryani','Main',249,1],[3,1,'Double Ka Meetha','Dessert',99,1],[4,2,'Masala Dosa','Main',90,1],[5,2,'Idli Vada','Main',70,1],[6,2,'Filter Coffee','Beverage',40,1],[7,3,'Butter Chicken','Main',349,0],[8,3,'Dal Makhani','Main',249,1],[9,3,'Butter Naan','Bread',45,1],[10,4,'Margherita Pizza','Main',299,1],[11,4,'Pepperoni Pizza','Main',449,0],[12,4,'Garlic Bread','Side',149,1],[13,5,'Pongal','Main',80,1],[14,5,'Ghee Roast Dosa','Main',120,1],[15,6,'Quinoa Salad','Main',329,1],[16,6,'Cold Pressed Juice','Beverage',149,1]]},
  orders:{about:'One row per order placed',cols:[
    ['order_id','INT','PK'],['customer_id','INT','FK:customers.customer_id'],['restaurant_id','INT','FK:restaurants.restaurant_id'],['partner_id','INT','FK:delivery_partners.partner_id'],['order_time','TIMESTAMP'],['status','VARCHAR(20)'],['payment_method','VARCHAR(10)'],['total_amount','DECIMAL(10,2)']],
    rows:[[101,1,2,1,'2026-03-01 08:15:00','DELIVERED','UPI',260],[102,1,3,1,'2026-03-01 20:40:00','DELIVERED','CARD',778],[103,2,4,2,'2026-03-02 13:05:00','DELIVERED','UPI',448],[104,3,5,3,'2026-03-02 09:00:00','DELIVERED','CASH',200],[105,4,2,null,'2026-03-03 19:30:00','CANCELLED','UPI',90],[106,7,1,4,'2026-03-04 21:10:00','DELIVERED','CARD',796],[107,2,4,2,'2026-03-05 22:00:00','DELIVERED','UPI',898],[108,6,4,2,'2026-03-06 12:30:00','DELIVERED','CASH',1046],[109,4,3,1,'2026-03-07 13:45:00','DELIVERED','UPI',339],[110,3,5,3,'2026-03-08 08:20:00','DELIVERED','UPI',320],[111,1,2,null,'2026-03-09 19:55:00','PREPARING','CARD',200],[112,7,1,4,'2026-03-09 20:30:00','OUT_FOR_DELIVERY','UPI',348]]},
  order_items:{about:'Which dishes are in each order (bridge table)',pk:['order_id','item_id'],cols:[
    ['order_id','INT','FK:orders.order_id'],['item_id','INT','FK:menu_items.item_id'],['quantity','INT','NN']],
    rows:[[101,4,2],[101,6,2],[102,7,1],[102,9,4],[102,8,1],[103,10,1],[103,12,1],[104,13,1],[104,14,1],[105,4,1],[106,1,2],[106,3,2],[107,11,2],[108,10,1],[108,11,1],[108,12,2],[109,8,1],[109,9,2],[110,14,2],[110,13,1],[111,4,1],[111,5,1],[111,6,1],[112,2,1],[112,3,1]]}
};

const ORDER=['restaurants','customers','delivery_partners','menu_items','orders','order_items'];

/* ---------- foodrun.py: the data as plain Python ---------- */
const pyLit=v=>v===null?'None':v===true?'True':v===false?'False':typeof v==='number'?String(v):JSON.stringify(v);
const foodrunPy=()=>{
  let s='"""FoodRun: the made-up food-delivery app used in every lesson.\n\nEach table is a list of dicts, one dict per row:\n    from foodrun import orders, customers\n"""\n\n';
  ORDER.forEach(t=>{
    const cols=T[t].cols.map(c=>c[0]);
    s+=`# ${T[t].about}\n${t} = [\n`+T[t].rows.map(r=>'    {'+cols.map((c,i)=>`"${c}": ${pyLit(/^is_/.test(c)&&r[i]!==null?!!r[i]:r[i])}`).join(', ')+'},').join('\n')+'\n]\n\n';
  });
  s+=`TABLES = {${ORDER.map(t=>`"${t}": ${t}`).join(', ')}}\n\n`;
  s+=String.raw`
def show(rows, n=None):
    """Print a list of dicts as a small table."""
    rows = list(rows)[:n] if n else list(rows)
    if not rows:
        print("(no rows)")
        return
    cols = list(rows[0].keys())
    width = {c: max(len(str(c)), *(len(str(r.get(c))) for r in rows)) for c in cols}
    print("  ".join(str(c).ljust(width[c]) for c in cols))
    print("  ".join("-" * width[c] for c in cols))
    for r in rows:
        print("  ".join(str(r.get(c)).ljust(width[c]) for c in cols))
    print(f"({len(rows)} row{'s' if len(rows) != 1 else ''})")


def make_db(path="data/foodrun.db"):
    """Create a SQLite file with all six FoodRun tables and return its path."""
    import os, sqlite3
    if os.path.exists(path):
        os.remove(path)
    con = sqlite3.connect(path)
    for name, rows in TABLES.items():
        cols = list(rows[0].keys())
        con.execute(f"CREATE TABLE {name} ({', '.join(cols)})")
        con.executemany(f"INSERT INTO {name} VALUES ({', '.join('?' * len(cols))})",
                        [tuple(r.values()) for r in rows])
    con.commit()
    con.close()
    return path
`;
  return s;
};

/* ---------- requests.py: a pretend web API, no real network ---------- */
const REQUESTS_PY=String.raw`"""A pretend version of the requests library for FoodRun's practice API.

This browser page has no internet, so this module answers requests to
https://api.foodrun.test/v1/... from FoodRun data. The calls look and behave
like the real requests library (status codes, json(), raise_for_status, Session).

Endpoints:
  GET  /orders?page=N&per_page=5&status=S   paginated orders, with a "next" link
  GET  /orders/<id>                         one order, or 404
  GET  /restaurants                         all restaurants
  GET  /secure/orders                       needs header Authorization: Bearer foodrun-demo-token
  GET  /flaky/orders                        fails with 503 twice, then works
  GET  /limited/orders                      first call gets 429 with Retry-After: 1
  GET  /slow/orders                         takes 3 seconds: a timeout below 3 raises Timeout
  POST /orders                              creates an order, returns 201
"""
import json as _json
import urllib.parse as _up
from foodrun import orders as _orders, restaurants as _restaurants

BASE = "https://api.foodrun.test/v1"
TOKEN = "foodrun-demo-token"


class RequestException(Exception):
    def __init__(self, *args, response=None, request=None):
        super().__init__(*args)
        self.response = response
        self.request = request


class HTTPError(RequestException):
    pass


class ConnectionError(RequestException):
    pass


class Timeout(RequestException):
    pass


class exceptions:
    RequestException = RequestException
    HTTPError = HTTPError
    ConnectionError = ConnectionError
    Timeout = Timeout


class Response:
    def __init__(self, status_code, body=None, headers=None, url=""):
        self.status_code = status_code
        self.url = url
        self.headers = {"Content-Type": "application/json", **(headers or {})}
        self.text = body if isinstance(body, str) else _json.dumps(body)
        self.ok = status_code < 400
        self.reason = {200: "OK", 201: "Created", 401: "Unauthorized", 404: "Not Found",
                       429: "Too Many Requests", 503: "Service Unavailable"}.get(status_code, "")

    def json(self):
        return _json.loads(self.text)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise HTTPError(f"{self.status_code} {self.reason} for url: {self.url}", response=self)

    def __repr__(self):
        return f"<Response [{self.status_code}]>"


_calls = {}


def _count(key):
    _calls[key] = _calls.get(key, 0) + 1
    return _calls[key]


def _route(method, url, params=None, headers=None, json=None, timeout=None):
    parts = _up.urlsplit(url)
    query = dict(_up.parse_qsl(parts.query))
    query.update({k: str(v) for k, v in (params or {}).items() if v is not None})
    full = f"{parts.scheme}://{parts.netloc}{parts.path}" + (("?" + _up.urlencode(query)) if query else "")
    if parts.netloc != "api.foodrun.test":
        raise ConnectionError(f"Can't reach {parts.netloc or url}: this page has no internet. "
                              f"Use the practice API at {BASE}/...")
    path = parts.path.replace("/v1", "", 1).rstrip("/")
    headers = headers or {}
    if method == "POST" and path == "/orders":
        body = dict(json or {})
        body["order_id"] = 113
        return Response(201, body, url=full)
    if path.startswith("/slow"):
        if timeout is not None and (timeout[1] if isinstance(timeout, tuple) else timeout) < 3:
            raise Timeout(f"The server did not answer within {timeout} seconds ({full})")
        path = path.replace("/slow", "", 1)
    if path.startswith("/flaky"):
        if _count("flaky") <= 2:
            return Response(503, {"error": "service unavailable, try again"}, url=full)
        path = path.replace("/flaky", "", 1)
    if path.startswith("/limited"):
        if _count("limited") == 1:
            return Response(429, {"error": "too many requests"}, {"Retry-After": "1"}, url=full)
        path = path.replace("/limited", "", 1)
    if path.startswith("/secure"):
        if headers.get("Authorization") != f"Bearer {TOKEN}":
            return Response(401, {"error": "missing or wrong token"}, url=full)
        path = path.replace("/secure", "", 1)
    if path == "/restaurants":
        return Response(200, {"data": _restaurants}, url=full)
    if path.startswith("/orders/"):
        oid = path.split("/")[-1]
        match = [o for o in _orders if str(o["order_id"]) == oid]
        return Response(200, match[0], url=full) if match else Response(404, {"error": f"order {oid} not found"}, url=full)
    if path == "/orders":
        rows = [o for o in _orders if "status" not in query or o["status"] == query["status"]]
        page, per = int(query.get("page", 1)), int(query.get("per_page", 5))
        pages = max(1, -(-len(rows) // per))
        data = rows[(page - 1) * per: page * per]
        nxt = None
        if page < pages:
            q2 = dict(query, page=page + 1)
            nxt = f"{BASE}/orders?" + _up.urlencode(q2)
        return Response(200, {"page": page, "per_page": per, "total_pages": pages,
                              "total": len(rows), "data": data, "next": nxt}, url=full)
    return Response(404, {"error": f"no endpoint {parts.path}"}, url=full)


def get(url, params=None, headers=None, timeout=None, **kwargs):
    return _route("GET", url, params=params, headers=headers, timeout=timeout)


def post(url, json=None, data=None, headers=None, timeout=None, **kwargs):
    return _route("POST", url, headers=headers, json=json, timeout=timeout)


class Session:
    def __init__(self):
        self.headers = {}

    def get(self, url, params=None, headers=None, timeout=None, **kwargs):
        return get(url, params=params, headers={**self.headers, **(headers or {})}, timeout=timeout)

    def post(self, url, json=None, headers=None, timeout=None, **kwargs):
        return post(url, json=json, headers={**self.headers, **(headers or {})}, timeout=timeout)

    def mount(self, prefix, adapter):
        pass

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
`;

/* ---------- messy practice files in data/ ---------- */
const FILES={
'data/orders.csv':`order_id,customer_id,restaurant_id,order_date,amount,status,payment_method
101,1,2,2026-03-01,260,DELIVERED,UPI
102,1,3,2026-03-01,778,delivered,CARD
103,2,4,2026-03-02,448,DELIVERED ,UPI
104,3,5,2026-03-02,200,Delivered,CASH
105,4,2,2026-03-03,90,CANCELLED,UPI
106,7,1,2026-03-04,796,DELIVERED,CARD
107,2,4,05/03/2026,898,DELIVERED,UPI
108,6,4,2026-03-06,1046,DELIVERED,CASH
108,6,4,2026-03-06,1046,DELIVERED,CASH
109,4,3,2026-03-07,339,DELIVERED,UPI
110,3,5,2026-03-08,32O,DELIVERED,UPI
111,1,2,2026-03-09,,PREPARING,CARD
112,7,1,2026-03-09,348,OUT_FOR_DELIVERY,UPI
113,99,6,2026-03-09,150,DELIVERED,UPI
`,
'data/menu.csv':'item_id,restaurant_id,item_name,category,price,is_veg\n'+T.menu_items.rows.map(r=>r.join(',')).join('\n')+'\n',
'data/customers.json':`[
  {"customer_id": 1, "name": "Anil",   "email": "anil@mail.com",   "address": {"city": "Bangalore", "pincode": "560001"}, "signup_date": "2025-11-01", "tags": ["premium"]},
  {"customer_id": 2, "name": "Bhavna", "email": "bhavna@mail.com", "address": {"city": "Mumbai",    "pincode": "400001"}, "signup_date": "2025-12-15", "tags": ["premium", "early-adopter"]},
  {"customer_id": 3, "name": "Chetan", "email": "chetan@mail.com", "address": {"city": "Chennai",   "pincode": null},     "signup_date": "2026-01-07", "tags": []},
  {"customer_id": 4, "name": "Deepa",  "email": "deepa@mail.com",  "address": {"city": "Bangalore"},                      "signup_date": "2026-01-20", "tags": ["new"]},
  {"customer_id": 5, "name": "Farhan", "email": "farhan@mail.com", "address": {"city": "Hyderabad", "pincode": "500001"}, "signup_date": "2026-02-20"},
  {"customer_id": 6, "name": "Gita",   "email": null,              "address": {"city": "Mumbai",    "pincode": "400050"}, "signup_date": "2026-02-02", "tags": ["new"]},
  {"customer_id": 7, "name": "Harish",                             "address": {"city": "Hyderabad", "pincode": "500032"}, "signup_date": "2026-03-01", "tags": []}
]
`,
'data/events.jsonl':`{"user_id": 2, "event": "app_open", "screen": "home", "ts": "2026-03-05T21:30:00Z"}
{"user_id": 2, "event": "view_menu", "restaurant_id": 4, "ts": "2026-03-05T21:41:00Z"}
{"user_id": 4, "event": "app_open", "screen": "home", "ts": "2026-03-07T13:20:00Z"}
{"user_id": 2, "event": "add_to_cart", "restaurant_id": 4, "item_id": 11, "ts": "2026-03-05T21:45:00Z"}
{"user_id": 4, "event": "view_menu", "restaurant_id": 3, "ts": "2026-03-07T13:30:00Z"}
{"user_id": 2, "event": "view_menu", "restaurant_id": 4, "ts": "2026-03-05T21:10:00Z"}
{"user_id": 4, "event": "add_to_cart", "restaurant_id": 3, "item_id": 8, "ts": "2026-03-07T13:38:00Z"}
{"user_id": 3, "event": "app_open", "screen": "home", "ts":
{"user_id": 2, "event": "checkout", "restaurant_id": 4, "order_id": 107, "amount": 898, "ts": "2026-03-05T22:00:00Z"}
{"user_id": 4, "event": "checkout", "restaurant_id": 3, "order_id": 109, "amount": 339, "ts": "2026-03-07T13:45:00Z"}
{"user_id": 1, "event": "app_open", "screen": "offers", "ts": "2026-03-09T19:40:00Z"}
`,
'data/app.log':`2026-03-10 02:00:01 INFO  pipeline started run_id=r42
2026-03-10 02:00:02 INFO  extracted rows=14 source=data/orders.csv
2026-03-10 02:00:02 WARNING bad amount order_id=110 value=32O
2026-03-10 02:00:02 WARNING bad date order_id=107 value=05/03/2026
2026-03-10 02:00:02 WARNING duplicate order_id=108
2026-03-10 02:00:03 ERROR db connection failed attempt=1
2026-03-10 02:00:05 INFO  db connection ok attempt=2
2026-03-10 02:00:06 INFO  loaded rows=11 target=orders
2026-03-10 02:00:06 INFO  pipeline finished run_id=r42 seconds=5.1
`
};
(()=>{const cols=T.orders.cols.map(c=>c[0]);const rows=T.orders.rows.map(r=>Object.fromEntries(cols.map((c,i)=>[c,r[i]])));
  for(let p=1;p<=3;p++)FILES[`data/api/orders_page_${p}.json`]=JSON.stringify({page:p,per_page:5,total_pages:3,total:12,data:rows.slice((p-1)*5,p*5),next:p<3?`https://api.foodrun.test/v1/orders?page=${p+1}`:null},null,2)+'\n';})();
const FILES_ABOUT={
  'data/orders.csv':'14 order rows with real-world mess: status in mixed case and with a trailing space (102, 103, 104), a date written 05/03/2026 (107), an exact duplicate row (108), an amount typed as 32O with a letter O (110), a missing amount (111) and an unknown customer 99 (113)',
  'data/menu.csv':'The 16 dishes, clean',
  'data/customers.json':'7 customers with nested addresses: Chetan\'s pincode is null, Deepa has no pincode key, Farhan has no tags, Gita\'s email is null and Harish has no email key',
  'data/events.jsonl':'11 app events, one per line, out of time order; line 8 is cut off (broken JSON)',
  'data/app.log':'A nightly pipeline log with INFO, WARNING and ERROR lines and key=value fields',
  'data/api/orders_page_1.json':'Saved pages 1 to 3 of the practice API\'s /orders endpoint (5 orders per page)'
};

/* ---------- Python helper that runs your code ---------- */
const PRELUDE=String.raw`
import sys, io, ast, json, os, builtins, traceback
import warnings
warnings.filterwarnings("ignore", message=r"(?s).*Pyarrow will become")
HOME = "/home/pyodide"
if HOME not in sys.path:
    sys.path.insert(0, HOME)
os.chdir(HOME)
_KEEP = {"foodrun", "requests"}

class _Cap(io.TextIOBase):
    def __init__(self, tag, sink):
        self.tag, self.sink = tag, sink
    def write(self, s):
        if s:
            if self.sink and self.sink[-1][0] == self.tag:
                self.sink[-1][1] += s
            else:
                self.sink.append([self.tag, s])
        return len(s)
    def flush(self):
        pass
    def isatty(self):
        return False

def _fresh_modules():
    for name, m in list(sys.modules.items()):
        f = getattr(m, "__file__", None) or ""
        if f.startswith(HOME + "/"):
            del sys.modules[name]

def _pyrun_imports(code):
    from pyodide.code import find_imports
    try:
        names = find_imports(code)
    except Exception:
        return []
    split_out = {"sqlite3", "ssl", "lzma", "hashlib", "pydoc_data"}
    return [n for n in names
            if (n not in sys.stdlib_module_names or n in split_out)
            and not os.path.exists(f"{HOME}/{n}.py") and not os.path.isdir(f"{HOME}/{n}")]

def _fmt(e, src):
    out = {"type": type(e).__name__, "msg": str(e), "line": None, "src": None, "where": "code"}
    if isinstance(e, SyntaxError) and e.filename in ("<your code>", "<check>"):
        out["line"], out["where"] = e.lineno, ("check" if e.filename == "<check>" else "code")
        out["src"] = (e.text or "").rstrip()
        out["msg"] = e.msg
    tb = traceback.extract_tb(e.__traceback__)
    for fr in tb:
        if fr.filename in ("<your code>", "<check>"):
            out["line"], out["where"] = fr.lineno, ("check" if fr.filename == "<check>" else "code")
            lines = (src if fr.filename == "<your code>" else "").splitlines()
            if out["where"] == "code" and 0 < fr.lineno <= len(lines):
                out["src"] = lines[fr.lineno - 1].rstrip()
    keep = [fr for fr in tb if fr.filename in ("<your code>", "<check>") or fr.filename.startswith(HOME + "/")]
    out["tb"] = "Traceback (most recent call last):\n" + "".join(traceback.format_list(keep)) + "".join(traceback.format_exception_only(type(e), e))
    return out

async def _pyrun(code, stdin=None, check=None):
    import asyncio, logging
    _fresh_modules()
    sink, feed = [], list(stdin or [])
    old = (sys.stdout, sys.stderr, builtins.input, asyncio.run)
    def _input(prompt=""):
        sys.stdout.write(str(prompt))
        if not feed:
            raise EOFError("input() has no more answers. On this page, input() reads the answers given to the box.")
        v = str(feed.pop(0))
        sys.stdout.write(v + "\n")
        return v
    def _no_run(*a, **k):
        for x in a:
            if hasattr(x, "close"):
                x.close()
        raise RuntimeError("In this browser page, write 'await main()' instead of 'asyncio.run(main())'. In a normal .py file, asyncio.run(main()) is right.")
    res = {"ok": True, "value": None, "error": None}
    sys.stdout, sys.stderr, builtins.input, asyncio.run = _Cap("out", sink), _Cap("err", sink), _input, _no_run
    root = logging.getLogger()
    for h in root.handlers[:]:
        root.removeHandler(h)
    root.setLevel(logging.WARNING)
    ns = {"__name__": "__main__", "__builtins__": builtins}
    flags = ast.PyCF_ALLOW_TOP_LEVEL_AWAIT
    try:
        tree = ast.parse(code, "<your code>", "exec")
        last = None
        if tree.body and isinstance(tree.body[-1], ast.Expr):
            last = ast.Expression(tree.body.pop().value)
        co = compile(tree, "<your code>", "exec", flags=flags)
        r = eval(co, ns)
        if asyncio.iscoroutine(r):
            await r
        if last is not None:
            v = eval(compile(last, "<your code>", "eval", flags=flags), ns)
            if asyncio.iscoroutine(v):
                v = await v
            if v is not None:
                rep = repr(v)
                res["value"] = rep if len(rep) <= 4000 else rep[:4000] + " ..."
        if check:
            r = eval(compile(check, "<check>", "exec", flags=flags), ns)
            if asyncio.iscoroutine(r):
                await r
    except BaseException as e:
        res["ok"] = False
        res["error"] = _fmt(e, code)
    finally:
        try:
            sys.stdout.flush()
        except Exception:
            pass
        sys.stdout, sys.stderr, builtins.input, asyncio.run = old
    res["out"] = sink
    return json.dumps(res)
`;

/* ---------- the worker ---------- */
const PYODIDE='https://cdn.jsdelivr.net/pyodide/v0.26.4/full/';
const WORKER=`
importScripts(${JSON.stringify(PYODIDE+'pyodide.js')});
let py=null;
const say=(m)=>self.postMessage(m);
const writeFiles=(files)=>{for(const [p,c] of Object.entries(files)){const full='/home/pyodide/'+p;py.FS.mkdirTree(full.replace(/\\/[^/]*$/,''));py.FS.writeFile(full,c)}};
const wipe=(dir,keep)=>{for(const n of py.FS.readdir(dir)){if(n==='.'||n==='..')continue;const p=dir+'/'+n;if(keep.includes(p))continue;const st=py.FS.stat(p);if(py.FS.isDir(st.mode)){wipe(p,keep);try{py.FS.rmdir(p)}catch(e){}}else py.FS.unlink(p)}};
self.onmessage=async(e)=>{
  const m=e.data;
  try{
    if(m.type==='init'){
      py=await loadPyodide({indexURL:${JSON.stringify(PYODIDE)}});
      writeFiles(m.modules);writeFiles(m.files);
      await py.runPythonAsync(m.prelude);
      say({id:m.id,ok:true,version:py.version});
    }else if(m.type==='run'){
      const scan=(m.code+'\\n'+(m.check||''));
      const need=py.globals.get('_pyrun_imports')(scan).toJs();
      /* zoneinfo needs the tzdata package: the browser has no system zone files */
      if(scan.includes('zoneinfo')&&!need.includes('tzdata'))need.push('tzdata');
      for(const n of need){try{await py.loadPackage(n,{messageCallback:t=>{if(/^Loading/.test(t))say({id:m.id,progress:t})},errorCallback:()=>{}})}catch(e){/* not a Pyodide package: Python raises ModuleNotFoundError itself */}}
      const run=py.globals.get('_pyrun');
      const txt=await run.callKwargs(m.code,{stdin:py.toPy(m.stdin||[]),check:m.check||null});
      run.destroy();
      say({id:m.id,ok:true,result:JSON.parse(txt)});
    }else if(m.type==='reset'){
      wipe('/home/pyodide',Object.keys(m.modules).map(p=>'/home/pyodide/'+p));
      writeFiles(m.modules);writeFiles(m.files);
      say({id:m.id,ok:true});
    }else if(m.type==='write'){
      writeFiles(m.files);say({id:m.id,ok:true});
    }
  }catch(err){say({id:m.id,ok:false,error:String(err&&err.message||err)})}
};`;

let worker=null,ready=null,seq=0;
const waiting=new Map();
const MODULES=()=>({'foodrun.py':foodrunPy(),'requests.py':REQUESTS_PY});
const EXTRA_FILES={};
const allFiles=()=>Object.assign({},FILES,EXTRA_FILES);
const post=(msg,onProgress)=>new Promise((res,rej)=>{const id=++seq;waiting.set(id,{res,rej,onProgress});worker.postMessage(Object.assign({id},msg))});
const start=()=>{
  const url=URL.createObjectURL(new Blob([WORKER],{type:'text/javascript'}));
  worker=new Worker(url);
  worker.onmessage=e=>{const m=e.data,w=waiting.get(m.id);if(!w)return;if(m.progress){w.onProgress&&w.onProgress(m.progress);return}waiting.delete(m.id);m.ok?w.res(m):w.rej(new Error(m.error))};
  worker.onerror=e=>{const err=new Error('The Python engine could not start in this browser ('+(e.message||'worker error')+').');waiting.forEach(w=>w.rej(err));waiting.clear()};
  ready=post({type:'init',modules:MODULES(),files:allFiles(),prelude:PRELUDE});
  return ready;
};
const load=()=>ready||start();
let queue=Promise.resolve();
const TIMEOUT=o=>(o&&o.timeout)||15000;
const run=(code,o={})=>{
  const job=queue.then(()=>load()).then(()=>new Promise((res,rej)=>{
    let done=false;
    const t=setTimeout(()=>{if(done)return;done=true;kill();res({ok:false,stopped:true,out:[],error:{type:'Stopped',msg:`Your code ran for ${TIMEOUT(o)/1000} seconds, so the page stopped it. Is there a loop that never ends?`}})},TIMEOUT(o));
    current={stop:()=>{if(done)return;done=true;clearTimeout(t);kill();res({ok:false,stopped:true,out:[],error:{type:'Stopped',msg:'You stopped the code.'}})}};
    post({type:'run',code,check:o.check||null,stdin:o.stdin||[]},o.onProgress).then(m=>{if(done)return;done=true;clearTimeout(t);res(m.result)},err=>{if(done)return;done=true;clearTimeout(t);rej(err)});
  })).finally(()=>{current=null});
  queue=job.catch(()=>{});
  return job;
};
let current=null;
const kill=()=>{if(worker)worker.terminate();worker=null;ready=null;waiting.forEach(w=>w.rej(new Error('stopped')));waiting.clear()};
const stop=()=>{if(current)current.stop()};
const resetFiles=()=>load().then(()=>post({type:'reset',modules:MODULES(),files:allFiles()}));
const addFiles=files=>{Object.assign(EXTRA_FILES,files);if(ready)return ready.then(()=>post({type:'write',files}));return Promise.resolve()};

/* ---------- friendly hints for common errors ---------- */
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const HINTS=[
  ['NameError',/name '(.+?)' is not defined/,m=>`Python doesn't know <code>${esc(m[1])}</code> yet. Check the spelling (names are case-sensitive) and that it is created above this line.`],
  ['IndentationError',/./,()=>'The spaces at the start of a line are off. Lines inside a block (after a line ending in a colon) need 4 more spaces than the line that opens it.'],
  ['SyntaxError',/expected ':'/,()=>'Lines that open a block (<code>if</code>, <code>for</code>, <code>while</code>, <code>def</code>, <code>class</code>) end with a colon.'],
  ['SyntaxError',/unterminated string/,()=>'A quote was opened but never closed on this line.'],
  ['SyntaxError',/never closed|unmatched/,()=>'A bracket is not closed (or closed twice). Count the ( [ { and their partners.'],
  ['SyntaxError',/./,()=>'Python could not read this line. Look for a missing colon, bracket, quote or comma.'],
  ['TypeError',/can only concatenate str/,()=>'You joined text and a number with +. Turn the number into text with <code>str()</code>, or use an f-string.'],
  ['TypeError',/unsupported operand/,()=>'These two values can\'t be combined with this operator. Check their types with <code>type()</code>.'],
  ['TypeError',/'NoneType'/,()=>'Something is <code>None</code> here. A function without <code>return</code> gives back None.'],
  ['TypeError',/not subscriptable/,()=>'You used [ ] on a value that has no items, such as a number or None.'],
  ['TypeError',/missing \d+ required positional argument/,()=>'The function needs more arguments than you passed.'],
  ['TypeError',/takes \d+ positional arguments? but \d+ (were|was) given/,()=>'You passed more arguments than the function accepts. Methods count <code>self</code> too.'],
  ['TypeError',/not iterable/,()=>'You looped over (or unpacked) a value that holds no items.'],
  ['KeyError',/./,()=>'That key isn\'t in the dictionary. Use <code>d.get(key)</code> to get None instead, or check <code>key in d</code> first.'],
  ['IndexError',/./,()=>'There is no item at that position. Positions start at 0, so the last one is <code>len(x) - 1</code>.'],
  ['ValueError',/invalid literal for int|could not convert string to float/,()=>'That text isn\'t a number. Clean it first, or catch <code>ValueError</code>.'],
  ['ValueError',/too many values to unpack|not enough values to unpack/,()=>'The number of names on the left doesn\'t match the number of items on the right.'],
  ['AttributeError',/./,()=>'That value has no attribute or method with this name. Check the spelling, or look with <code>dir(x)</code>.'],
  ['ZeroDivisionError',/./,()=>'You divided by zero.'],
  ['FileNotFoundError',/./,()=>'There is no file at that path. The practice files are in <code>data/</code>; see them with <code>import os; print(os.listdir("data"))</code>.'],
  ['ModuleNotFoundError',/./,()=>'That package isn\'t available in this browser Python. The standard library, pandas and numpy are.'],
  ['RecursionError',/./,()=>'The function called itself too many times. Check that it has a case that stops.'],
  ['EOFError',/./,m=>esc(m.input)],
  ['RuntimeError',/can't start new thread|thread/i,()=>'This browser Python can\'t start threads or processes. The lesson explains what this code does on your own computer.'],
  ['Stopped',/./,()=>''],
];
const hintFor=e=>{const h=HINTS.find(([t,re])=>t===e.type&&re.test(e.msg));return h?h[2](e.msg.match(h[1])||{input:e.msg}):''};

/* ---------- styles (same look as the SQL lessons) ---------- */
let cssDone=false;
const css=()=>{if(cssDone)return;cssDone=true;const s=document.createElement('style');s.textContent=`
.frp{display:grid;gap:10px}
.frp-top{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.frp-top .sp{flex:1}
.frp-b{min-height:44px;padding:0 14px;border-radius:10px;border:1px solid var(--line2);background:var(--bg);color:var(--ink);font:600 15px "Inter",system-ui,sans-serif;cursor:pointer}
.frp-b:hover{background:var(--pan)}
.frp-b.run{background:var(--acc);border-color:var(--acc);color:#1f1a12}
.frp-b:disabled{opacity:.4;cursor:default}
.frp-b[hidden]{display:none}
.frp-b:focus-visible,.frp-ed:focus-visible,.frp-ex button:focus-visible{outline:3px solid var(--acc);outline-offset:2px}
.frp-st{font-size:13px;color:var(--mut);white-space:nowrap}
.frp-ex{display:flex;flex-wrap:wrap;gap:6px}
.frp-ex button{min-height:36px;padding:0 12px;border-radius:99px;border:1px solid var(--line);background:var(--card);color:var(--ink);font:600 13px "Inter",system-ui,sans-serif;cursor:pointer}
.frp-ex button:hover{border-color:var(--ink)}
.frp-ed{font-variant-ligatures:none;font-feature-settings:"liga" 0,"calt" 0;width:100%;min-height:150px;resize:vertical;font:15px/1.55 "JetBrains Mono",ui-monospace,Menlo,monospace;padding:12px 14px;border-radius:12px;border:1px solid var(--line);background:var(--pan);color:var(--ink);tab-size:4;white-space:pre;overflow-wrap:normal;overflow-x:auto}
.frp-out{border:1px solid var(--line);border-radius:12px;background:var(--card);min-height:64px;overflow:hidden}
.frp-msg{padding:12px 14px;font-size:15px}
.frp-msg.ok{font-weight:600}
.pyo{margin:0;padding:12px 14px;font:14px/1.55 "JetBrains Mono",ui-monospace,monospace;white-space:pre;overflow-wrap:normal;max-height:420px;overflow:auto;font-variant-ligatures:none;tab-size:4;background:none;border:0;border-radius:0}
.pyo .e{color:var(--bad)}
.pyo .v{color:var(--acc-ink)}
.pyo:empty{display:none}
.pyerr{padding:12px 14px;border-top:1px solid var(--line);font-size:15px}
.pyerr b{color:var(--bad)}
.pyerr pre{margin:6px 0;padding:8px 10px;background:var(--pan);border:1px solid var(--line);border-radius:8px;font:13px/1.5 "JetBrains Mono",monospace;overflow-x:auto;white-space:pre}
.pyerr details{margin-top:6px;font-size:14px}
.pyerr summary{cursor:pointer;color:var(--mut)}
.frp-meta{display:flex;justify-content:space-between;gap:8px;padding:6px 12px;font-size:13px;color:var(--mut);border-top:1px solid var(--line)}
.frp-ck{padding:10px 14px;font-weight:700;border-top:1px solid var(--line)}
.frp-ck.yes{color:var(--ink);background:color-mix(in srgb,var(--acc) 16%,transparent)}
.frp-ck.no{color:var(--bad)}
.frp-ck pre{font-weight:400;margin:6px 0 0;padding:8px 10px;background:var(--pan);border:1px solid var(--line);border-radius:8px;font:13px/1.5 "JetBrains Mono",monospace;white-space:pre-wrap;color:var(--ink)}
.frq{display:grid;gap:14px}
.frq-c{border:1px solid var(--line);border-radius:12px;padding:14px 16px;background:var(--card)}
.frq-q{margin:0 0 10px}
.frq-code{font-variant-ligatures:none;margin:0 0 10px;padding:10px 12px;border-radius:8px;background:var(--pan);font:14px/1.5 "JetBrains Mono",monospace;overflow-x:auto;white-space:pre}
.frq-o{display:flex;flex-wrap:wrap;gap:8px}
.frq-b{min-height:44px;padding:6px 14px;border-radius:10px;border:1px solid var(--line2);background:var(--bg);color:var(--ink);font:500 15px "Inter",system-ui,sans-serif;cursor:pointer;text-align:left}
.frq-b:hover:not(:disabled){border-color:var(--mut)}
.frq-b:disabled{cursor:default}
.frq-b.right{border-color:var(--acc);background:color-mix(in srgb,var(--acc) 26%,var(--card));font-weight:600}
.frq-b.wrong{border-color:var(--bad);color:var(--bad)}
.frq-w{margin:10px 0 0;font-size:15px}
.frq-s{margin:0;font-weight:600;display:flex;gap:12px;align-items:center}
.frx{display:grid;gap:12px}
.frx-list{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.frx-n{width:40px;height:40px;border-radius:50%;border:1px solid var(--line2);background:var(--card);color:var(--ink);font:600 15px "Inter",system-ui,sans-serif;cursor:pointer}
.frx-n.on{border-color:var(--acc);box-shadow:0 0 0 3px color-mix(in srgb,var(--acc) 35%,transparent)}
.frx-n.ok{background:color-mix(in srgb,var(--acc) 35%,var(--card));border-color:var(--acc)}
.frx-n:focus-visible{outline:2px solid var(--acc-ink,var(--ink));outline-offset:2px}
.frx-p{font-size:14px;color:var(--mut);margin-left:6px}
.frx-task{background:var(--pan);border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.frx-q{margin:0 0 8px}
.frx-s{color:var(--mut);font-size:14px}
.frx-act{display:flex;flex-wrap:wrap;gap:8px}
.frx-hint{margin:8px 0 0;color:var(--mut);font-size:15px}
.frn{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:12px;align-items:center}
.frn-a{display:block;padding:12px 14px;border:1px solid var(--line2);border-radius:12px;background:var(--card);color:var(--ink);text-decoration:none;font-weight:600}
.frn-a:last-child{text-align:right}
.frn-a small{display:block;font-weight:500;color:var(--mut);font-size:13px}
.frn-a.off{opacity:.55}
a.frn-a:hover{border-color:var(--acc)}
.frn-pg{color:var(--ink);font-weight:600;font-size:15px}
.frn-mid{display:flex;flex-direction:column;align-items:center;gap:6px;text-align:center}
@media(max-width:600px){.frn{grid-template-columns:minmax(0,1fr)}.frn-a:last-child{text-align:left}.frn-mid{order:3;flex-direction:row;justify-content:center;gap:18px}}
`;document.head.appendChild(s)};

/* ---------- output rendering ---------- */
const norm=s=>String(s||'').replace(/\r/g,'').split('\n').map(l=>l.replace(/\s+$/,'')).join('\n').replace(/\n+$/,'');
const stdoutOf=r=>(r.out||[]).filter(x=>x[0]==='out').map(x=>x[1]).join('');
const outputHTML=(r,ms)=>{
  let h=`<pre class=pyo>${(r.out||[]).map(([t,s])=>t==='err'?`<span class=e>${esc(s)}</span>`:esc(s)).join('')}${r.value!=null?`<span class=v>${(r.out||[]).length&&!/\n$/.test((r.out[r.out.length-1]||[])[1]||'')?'\n':''}${esc(r.value)}</span>`:''}</pre>`;
  if(r.error){const e=r.error;
    if(e.type==='Stopped')h+=`<div class=pyerr><b>Stopped.</b> ${esc(e.msg)}</div>`;
    else if(e.where==='check'&&e.type==='AssertionError')h+='';
    else h+=`<div class=pyerr><b>${esc(e.type)}${e.line?` on line ${e.line}`:''}${e.where==='check'?' (in the checker)':''}:</b> ${esc(e.msg)}${e.src?`<pre>${esc(e.src)}</pre>`:''}<div>${hintFor(e)}</div>${e.tb?`<details><summary>Full traceback</summary><pre>${esc(e.tb)}</pre></details>`:''}</div>`;}
  if(!(r.out||[]).length&&r.value==null&&!r.error)h+=`<div class=frp-msg>Done. Nothing was printed. Use <code>print()</code> to see values.</div>`;
  if(ms!=null)h+=`<div class=frp-meta><span>${r.ok?'Ran without errors':'Stopped with an error'}</span><span>${ms<1000?Math.round(ms)+' ms':(ms/1000).toFixed(1)+' s'}</span></div>`;
  return h;
};

/* ---------- the code box ---------- */
const STATUS={loading:'Loading Python (first time only, a few seconds)…'};
const mount=(el,o={})=>{
  css();
  const key='pyp-'+(o.id||el.id||'x');
  let saved=null;try{saved=localStorage.getItem(key)}catch(e){}
  el.classList.add('frp');
  el.innerHTML=`${o.examples?`<div class=frp-ex>${o.examples.map((x,i)=>`<button type=button data-i="${i}">${esc(x.label)}</button>`).join('')}</div>`:''}
  <textarea class=frp-ed spellcheck=false autocapitalize=off autocomplete=off aria-label="Python editor" rows="${o.rows||8}"></textarea>
  <div class=frp-top><button type=button class="frp-b run">Run code</button><button type=button class="frp-b py-stop" hidden>Stop</button><span class=frp-st>Ctrl or ⌘ + Enter</span><span class=sp></span>${o.files?'<button type=button class="frp-b py-rf">Reset files</button>':''}</div>
  <div class=frp-out aria-live=polite><div class=frp-msg>${o.autorun===false?'Press Run code.':STATUS.loading}</div></div>`;
  const ed=el.querySelector('.frp-ed'),out=el.querySelector('.frp-out'),runB=el.querySelector('.run'),stopB=el.querySelector('.py-stop');
  ed.value=(o.keep!==false&&saved)||o.code||'print("Hello from FoodRun")';
  const api={el,ed,challenge:o.challenge||null,stdin:o.stdin||null};
  let busy=false;
  const go=async()=>{
    if(busy)return;
    const code=ed.value;if(!code.trim())return;
    try{localStorage.setItem(key,code)}catch(e){}
    busy=true;runB.disabled=true;stopB.hidden=false;
    out.innerHTML=`<div class=frp-msg>${ready?'Running…':STATUS.loading}</div>`;
    const t0=performance.now();
    try{
      const ch=api.challenge;
      const r=await run(code,{stdin:api.stdin||[],check:ch&&ch.test||null,timeout:o.timeout,onProgress:p=>{out.innerHTML=`<div class=frp-msg>${esc(p.replace(/^Loading /,'Loading package: '))} (first time only)…</div>`}});
      let h=outputHTML(r,performance.now()-t0);
      if(ch&&!r.stopped){
        let ok=false,msg='';
        if(ch.test){ok=r.ok;if(!ok)msg=r.error&&r.error.where==='check'&&r.error.type==='AssertionError'?(r.error.msg||'The checker found a difference.'):'Fix the error above first.'}
        else{const ref=await run(ch.sol,{stdin:api.stdin||[]});const want=norm(stdoutOf(ref)),got=norm(stdoutOf(r));ok=r.ok&&want===got;
          if(!ok){if(!r.ok)msg='Fix the error above first.';else{const a=want.split('\n'),b=got.split('\n');let i=0;while(i<a.length&&a[i]===b[i])i++;msg=`Your output differs from the expected output at line ${i+1}.<pre>Expected: ${esc(a[i]===undefined?'(nothing more)':a[i])}\nYou got:  ${esc(b[i]===undefined?'(nothing more)':b[i])}</pre>`}}}
        h+=`<div class="frp-ck ${ok?'yes':'no'}">${ok?'Correct. Your code passes the check.':'Not yet. '+msg}</div>`;
        if(ok&&o.onSolve)o.onSolve(ch);
      }
      out.innerHTML=h;
    }catch(e){out.innerHTML=`<div class="pyerr"><b>The Python engine is not available.</b> ${esc(e.message)} You can still read the code and run it in Python on your computer.</div>`}
    finally{busy=false;runB.disabled=false;stopB.hidden=true}
  };
  api.run=go;api.set=(c,runNow)=>{ed.value=c;if(runNow)go()};
  runB.onclick=go;stopB.onclick=stop;
  ed.addEventListener('keydown',e=>{
    if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();go()}
    if(e.key==='Tab'&&!e.shiftKey){e.preventDefault();const s=ed.selectionStart;ed.setRangeText('    ',s,ed.selectionEnd,'end')}
  });
  if(o.examples)el.querySelector('.frp-ex').addEventListener('click',e=>{const b=e.target.closest('[data-i]');if(b){const x=o.examples[+b.dataset.i];ed.value=x.code;if(x.stdin)api.stdin=x.stdin;go()}});
  const rf=el.querySelector('.py-rf');if(rf)rf.onclick=()=>resetFiles().then(()=>{out.innerHTML='<div class="frp-msg ok">Files reset. data/ is back to the original practice files, and files you made are gone.</div>'},e=>{out.innerHTML=`<div class=pyerr>${esc(e.message)}</div>`});
  if(o.autorun!==false)go();
  return api;
};

/* ---------- practice set ---------- */
const practice=(el,o)=>{
  css();
  const key='pyx-'+o.id,tasks=o.tasks;let done=new Set();
  try{done=new Set(JSON.parse(localStorage.getItem(key)||'[]'))}catch(e){}
  el.classList.add('frx');
  el.innerHTML=`<div class=frx-list role=list></div><div class=frx-task aria-live=polite></div><div class=frx-ed></div>`;
  const list=el.querySelector('.frx-list'),box=el.querySelector('.frx-task');
  let cur=0;
  const api=mount(el.querySelector('.frx-ed'),{id:'pyx-'+o.id,rows:o.rows||8,keep:false,autorun:false,code:'',files:o.files,onSolve:c=>{if(!done.has(c.i)){done.add(c.i);try{localStorage.setItem(key,JSON.stringify([...done]))}catch(e){}draw()}}});
  const draw=()=>{list.innerHTML=tasks.map((t,i)=>`<button type=button role=listitem class="frx-n${done.has(i)?' ok':''}${i===cur?' on':''}" data-i="${i}" aria-label="Task ${i+1}${done.has(i)?', solved':''}">${done.has(i)?'✓':i+1}</button>`).join('')+`<span class=frx-p>${done.size} of ${tasks.length} solved</span>`};
  const open=i=>{
    cur=i;const t=tasks[i];
    api.challenge={i,sol:t.sol,test:t.test||null};api.stdin=t.stdin||null;
    box.innerHTML=`<p class=frx-q><b>Task ${i+1}.</b> ${t.html?t.q:esc(t.q)}</p><div class=frx-act><button type=button class="frp-b frx-h">Hint</button><button type=button class="frp-b frx-a">Show answer</button>${i<tasks.length-1?'<button type=button class="frp-b frx-nx">Next task</button>':''}</div><p class=frx-hint hidden>${esc(t.h||'Look back at the examples above.')}</p>`;
    box.querySelector('.frx-h').onclick=()=>{box.querySelector('.frx-hint').hidden=false};
    box.querySelector('.frx-a').onclick=()=>api.set('# One correct answer (others exist)\n'+t.sol,false);
    const nx=box.querySelector('.frx-nx');if(nx)nx.onclick=()=>open(i+1);
    api.set(t.starter!=null?t.starter:`# Task ${i+1}: write your code below, then press Run code\n`,false);
    draw();
  };
  list.addEventListener('click',e=>{const b=e.target.closest('[data-i]');if(b)open(+b.dataset.i)});
  open(0);
  return api;
};

/* ---------- quick check ---------- */
const quiz=(el,o)=>{
  css();
  const qs=o.qs,got={};
  el.classList.add('frq');
  const draw=()=>{
    const ks=Object.keys(got).filter(k=>/^\d+$/.test(k)),right=ks.filter(k=>got[k]).length,ans=ks.length;
    el.innerHTML=qs.map((q,i)=>`<div class=frq-c><p class=frq-q><b>${i+1}.</b> ${q.html?q.q:esc(q.q)}</p>${q.code?`<pre class=frq-code>${esc(q.code)}</pre>`:''}<div class=frq-o>${q.opts.map((t,j)=>{const st=i in got?(j===q.a?' right':(got[i]===false&&got['p'+i]===j?' wrong':'')):'';return `<button type=button class="frq-b${st}" data-q="${i}" data-o="${j}"${i in got?' disabled':''}>${esc(t)}</button>`}).join('')}</div>${i in got?`<p class=frq-w>${got[i]?'Right.':'Not quite.'} ${q.html?q.why:esc(q.why)}</p>`:''}</div>`).join('')+`<p class=frq-s>${ans?`${right} of ${ans} right`:''}${ans===qs.length?` <button type=button class="frp-b frq-r">Try again</button>`:''}</p>`;
  };
  el.addEventListener('click',e=>{
    const b=e.target.closest('[data-q]');
    if(b){const i=+b.dataset.q,j=+b.dataset.o;got[i]=j===qs[i].a;got['p'+i]=j;draw();return}
    if(e.target.closest('.frq-r')){Object.keys(got).forEach(k=>delete got[k]);draw()}
  });
  draw();
};

/* ---------- lesson list and navigation ---------- */
/* [number, title, cloud artifact URL ('' if not published), local file name] */
const LESSONS=[
  ['01','Why Python, and setup','https://claude.ai/artifact/VUFEJm1X8DF56Qq5NcKJqj','01-why-python-and-setup.html'],
  ['02','Variables, types and operators','https://claude.ai/artifact/XHmwTZL2htYecXsgBP14ez','02-basics-variables-types-operators.html'],
  ['03','Control flow and comprehensions','https://claude.ai/artifact/8s6dsw4Q25SxaP8oP39kNo','03-control-flow-and-comprehensions.html'],
  ['04','Data structures','https://claude.ai/artifact/NeRbKCE3TFLUiuqmeKGvv6','04-data-structures.html'],
  ['05','Functions','https://claude.ai/artifact/VbSfVt91u4L4iFWptxZ53Q','05-functions.html'],
  ['06','Strings and regex','https://claude.ai/artifact/XPbyYGFMRHLaDfDMdwpPA1','06-strings-and-regex.html'],
  ['07','Files and data formats','https://claude.ai/artifact/QskbjBgudRgwawpwDVVQoA','07-files-and-data-formats.html'],
  ['08','Errors and logging','https://claude.ai/artifact/CojXNAv7xf2wU4DmgYQtz2','08-errors-and-logging.html'],
  ['09','Classes and dataclasses','https://claude.ai/artifact/2FATXaZ1MT7KsZHRuoBwv1','09-oop-and-dataclasses.html'],
  ['10','Generators, decorators, context managers','https://claude.ai/artifact/EBUMP9WVwpjhT7L5XbYB1C','10-generators-decorators-context-managers.html'],
  ['11','Modules, packages, config and CLI','','11-modules-packages-config-cli.html'],
  ['12','Dates, times and time zones','','12-datetime-and-timezones.html'],
  ['13','APIs with requests','','13-apis-with-requests.html'],
  ['14','Databases from Python','','14-databases-from-python.html'],
  ['15','pandas essentials','','15-pandas-essentials.html'],
  ['16','Testing and code quality','','16-testing-and-code-quality.html'],
  ['17','Performance and concurrency','','17-performance-and-concurrency.html'],
  ['18','Mini project: an ETL pipeline','','18-mini-project-etl.html'],
  ['19','Exercises and solutions','','19-exercises.html'],
  ['21','Interview questions','','21-interview-questions.html'],
  ['22','Practice plan and checklist','','22-practice-plan.html']
];
const PLAYGROUND=['https://claude.ai/artifact/4g2Z8txyBbxhsvaJ2r1Er6','python-playground.html'];
const HOME=['https://claude.ai/artifact/JUnpdQy4G7rDvXB5jMXzEu','index.html'];
const SQL_HOME=['https://claude.ai/artifact/4UUkoDdrJF64xT5wLiMqeT','../../chapter-01-sql/interactive/index.html'];
const LOCAL=location.protocol==='file:'||/^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);
const href=(cloud,file)=>LOCAL?file:cloud;
const lessonHref=l=>l?href(l[2],l[3]):'';
const localizeLinks=root=>{
  if(!LOCAL)return;
  const map={};LESSONS.forEach(l=>{if(l[2])map[l[2]]=l[3]});[PLAYGROUND,HOME,SQL_HOME].forEach(p=>{if(p[0])map[p[0]]=p[1]});
  (root||document).querySelectorAll('a[href^="https://claude.ai/artifact/"]').forEach(a=>{const k=a.getAttribute('href').split(/[?#]/)[0];if(map[k])a.setAttribute('href',map[k])});
};
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>localizeLinks());else localizeLinks();
addEventListener('load',()=>localizeLinks());
const nav=(el,n)=>{
  css();
  const i=LESSONS.findIndex(l=>l[0]===n),p=i>0?LESSONS[i-1]:null,x=i>=0?LESSONS[i+1]:null;
  const a=(l,dir)=>l?(lessonHref(l)?`<a class=frn-a href="${esc(lessonHref(l))}"><small>${dir}</small>${l[0]} · ${esc(l[1])}</a>`:`<span class="frn-a off"><small>${dir}</small>${l[0]} · ${esc(l[1])} (coming)</span>`):(dir==='Next'?'<span class="frn-a off"><small>Next</small>End of the Python chapter</span>':'<span></span>');
  const home=href(HOME[0],HOME[1]),pg=href(PLAYGROUND[0],PLAYGROUND[1]);
  el.innerHTML=`<nav class=frn aria-label="Lessons">${a(p,'Previous')}<span class=frn-mid>${home?`<a class=frn-pg href="${esc(home)}">All lessons</a>`:''}${pg?`<a class=frn-pg href="${esc(pg)}">Python playground</a>`:''}</span>${a(x,'Next')}</nav>`;
};

const rowsOf=t=>{const cols=T[t].cols.map(c=>c[0]);return T[t].rows.map(r=>Object.fromEntries(cols.map((c,i)=>[c,r[i]])))};
window.PY={T,ORDER,rowsOf,FILES,FILES_ABOUT,addFiles,load,run,stop,resetFiles,mount,practice,quiz,esc,
  LESSONS,PLAYGROUND,HOME,SQL_HOME,LOCAL,href,lessonHref,localizeLinks,nav,
  foodrunPy,REQUESTS_PY,stdoutOf,norm,get ready(){return !!ready}};
})();
