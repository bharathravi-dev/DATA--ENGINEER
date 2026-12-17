"""Diagrams as code (lesson 02): one YAML model -> C4 context, C4 container and data-flow diagrams in Mermaid,
plus checks that keep diagrams honest.

Mermaid has an experimental C4 syntax; flowcharts render everywhere (GitHub, VS Code, Obsidian), so we use
flowcharts with C4 conventions (edge labels are quoted because Mermaid rejects brackets in bare labels): people, the system, external systems; then containers inside the system.
"""
import yaml


def load(path):
    return yaml.safe_load(open(path))


def _id(name):
    return "".join(ch if ch.isalnum() else "_" for ch in name)


def context(m):
    """Level 1: the system as one box, with the people and external systems around it."""
    lines = ["flowchart LR"]
    for p in m["people"]:
        lines.append(f'  {_id(p["name"])}(["👤 {p["name"]}<br/><small>{p["description"]}</small>"])')
    lines.append(f'  {_id(m["system"]["name"])}["{m["system"]["name"]}<br/><small>{m["system"]["description"]}</small>"]')
    for e in m["external"]:
        lines.append(f'  {_id(e["name"])}["{e["name"]}<br/><small>external</small>"]:::ext')
    for r in m["context_relations"]:
        lines.append(f'  {_id(r["from"])} -->|"{r["label"]}"| {_id(r["to"])}')
    lines.append("  classDef ext fill:#eee,stroke:#999,color:#333")
    return "\n".join(lines)


def container(m):
    """Level 2: what runs inside the system and how the pieces talk."""
    lines = ["flowchart LR"]
    for e in m["external"]:
        lines.append(f'  {_id(e["name"])}["{e["name"]}"]:::ext')
    lines.append(f'  subgraph {_id(m["system"]["name"])}["{m["system"]["name"]}"]')
    for c in m["containers"]:
        lines.append(f'    {_id(c["name"])}["{c["name"]}<br/><small>{c["tech"]}</small>"]')
    lines.append("  end")
    for p in m["people"]:
        lines.append(f'  {_id(p["name"])}(["👤 {p["name"]}"])')
    for f in m["flows"]:
        lines.append(f'  {_id(f["from"])} -->|"{f["what"]}<br/>{f["protocol"]}"| {_id(f["to"])}')
    lines.append("  classDef ext fill:#eee,stroke:#999,color:#333")
    return "\n".join(lines)


def dataflow(m):
    """Data-flow diagram: datasets and their classification along each hop; restricted hops drawn thick."""
    lines = ["flowchart LR"]
    for f in m["flows"]:
        arrow = "==>" if f.get("classification") in ("confidential", "restricted") else "-->"
        lines.append(f'  {_id(f["from"])} {arrow}|"{f["what"]} ({f.get("classification", "?")}, {f.get("volume", "?")})"| {_id(f["to"])}')
    return "\n".join(lines)


def check(m):
    """Problems a reviewer would find in a diagram, found by code."""
    names = {p["name"] for p in m["people"]} | {e["name"] for e in m["external"]} | {c["name"] for c in m["containers"]}
    probs = []
    for f in m["flows"]:
        for end in ("from", "to"):
            if f[end] not in names:
                probs.append(f"flow '{f['what']}': unknown {end} '{f[end]}'")
        for k in ("protocol", "classification", "volume"):
            if not f.get(k):
                probs.append(f"flow '{f['what']}' ({f['from']} -> {f['to']}): no {k}")
    used = {f["from"] for f in m["flows"]} | {f["to"] for f in m["flows"]}
    for c in m["containers"]:
        if c["name"] not in used:
            probs.append(f"container '{c['name']}' has no flows (remove it or draw its connections)")
        if not c.get("owner"):
            probs.append(f"container '{c['name']}' has no owner")
    for e in m["external"]:
        if e["name"] not in {r["from"] for r in m["context_relations"]} | {r["to"] for r in m["context_relations"]}:
            probs.append(f"external system '{e['name']}' appears in no context relation")
    return probs


def render_markdown(m):
    return "\n".join([
        f"# {m['system']['name']}: diagrams", "",
        "Generated from the YAML model by `tools/diagrams.py`. Edit the model, not the diagrams.", "",
        "## Level 1: system context", "", "```mermaid", context(m), "```", "",
        "## Level 2: containers", "", "```mermaid", container(m), "```", "",
        "## Data flow with classification", "", "Thick arrows carry confidential or restricted data.", "",
        "```mermaid", dataflow(m), "```", ""])
