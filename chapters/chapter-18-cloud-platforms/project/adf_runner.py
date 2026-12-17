"""A tiny, partial interpreter for Azure Data Factory pipeline JSON, for learning only.
Runs Lookup, ForEach and Copy activities against Azure Blob storage (Azurite) and evaluates the dynamic-content
expressions used in adf/pl_copy_city_orders.json: @pipeline().parameters.x, @item().x, @activity('a').output.value,
concat, formatDateTime (yyyy, MM, dd), toLower, addDays. Real ADF has ~100 functions, many activity types,
integration runtimes, retries and monitoring; this shows how parameters and expressions flow through a pipeline."""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta


class Ctx:
    def __init__(self, params, item=None, outputs=None):
        self.params, self.item, self.outputs = params, item, outputs if outputs is not None else {}


def _split_args(s):
    out, depth, cur, q = [], 0, "", False
    for ch in s:
        if ch == "'" :
            q = not q
        if not q and ch == "(":
            depth += 1
        if not q and ch == ")":
            depth -= 1
        if not q and ch == "," and depth == 0:
            out.append(cur.strip()); cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def _fmt(dt, f):
    for a, b in [("yyyy", "%Y"), ("MM", "%m"), ("dd", "%d"), ("HH", "%H"), ("mm", "%M")]:
        f = f.replace(a, b)
    return dt.strftime(f)


def evaluate(expr, ctx):
    e = expr.strip()
    if e.startswith("@"):
        e = e[1:]
    if e.startswith("'") and e.endswith("'"):
        return e[1:-1]
    m = re.fullmatch(r"pipeline\(\)\.parameters\.(\w+)", e)
    if m:
        return ctx.params[m.group(1)]
    m = re.fullmatch(r"item\(\)\.(\w+)", e)
    if m:
        return ctx.item[m.group(1)]
    m = re.fullmatch(r"activity\('([^']+)'\)\.output\.(\w+)", e)
    if m:
        return ctx.outputs[m.group(1)][m.group(2)]
    m = re.fullmatch(r"(\w+)\((.*)\)", e, re.S)
    if m:
        fn, args = m.group(1), [evaluate(a, ctx) for a in _split_args(m.group(2))]
        if fn == "concat":
            return "".join(str(a) for a in args)
        if fn == "toLower":
            return str(args[0]).lower()
        if fn == "formatDateTime":
            return _fmt(datetime.fromisoformat(str(args[0])), args[1])
        if fn == "addDays":
            return (datetime.fromisoformat(str(args[0])) + timedelta(days=int(args[1]))).isoformat()
        raise NotImplementedError(fn)
    if re.fullmatch(r"-?\d+", e):
        return int(e)
    raise ValueError(f"cannot evaluate {expr}")


def resolve(v, ctx):
    if isinstance(v, dict) and v.get("type") == "Expression":
        return evaluate(v["value"], ctx)
    if isinstance(v, str) and v.startswith("@"):
        return evaluate(v, ctx)
    return v


def run_pipeline(pipeline, params, blob_service, log=print):
    props = pipeline["properties"]
    p = {k: d.get("defaultValue") for k, d in props.get("parameters", {}).items()}
    p.update(params or {})
    outputs, copied = {}, []

    def run_activity(act, item=None):
        ctx = Ctx(p, item, outputs)
        tp = act.get("typeProperties", {})
        if act["type"] == "Lookup":
            ds = {k: resolve(v, ctx) for k, v in tp["dataset"]["parameters"].items()}
            data = json.loads(blob_service.get_blob_client(ds["container"], ds["path"]).download_blob().readall())
            outputs[act["name"]] = {"value": data, "count": len(data)}
            log(f"  Lookup   {act['name']}: {len(data)} rows from {ds['container']}/{ds['path']}")
        elif act["type"] == "ForEach":
            items = resolve(tp["items"], ctx)
            workers = 1 if tp.get("isSequential") else tp.get("batchCount", 20)
            log(f"  ForEach  {act['name']}: {len(items)} items, up to {workers} in parallel")
            with ThreadPoolExecutor(workers) as ex:
                list(ex.map(lambda it: [run_activity(a, it) for a in tp["activities"]], items))
        elif act["type"] == "Copy":
            src = {k: resolve(v, ctx) for k, v in act["inputs"][0]["parameters"].items()}
            dst = {k: resolve(v, ctx) for k, v in act["outputs"][0]["parameters"].items()}
            data = blob_service.get_blob_client(src["container"], src["path"]).download_blob().readall()
            blob_service.get_blob_client(dst["container"], dst["path"]).upload_blob(data, overwrite=True)
            copied.append((src, dst, len(data)))
            log(f"  Copy     {src['container']}/{src['path']}  ->  {dst['container']}/{dst['path']}  ({len(data)} bytes)")
        else:
            raise NotImplementedError(act["type"])

    done = set()
    acts = props["activities"]
    while len(done) < len(acts):                       # run activities whose dependencies succeeded
        for a in acts:
            if a["name"] not in done and all(d["activity"] in done for d in a.get("dependsOn", [])):
                run_activity(a)
                done.add(a["name"])
    return copied
