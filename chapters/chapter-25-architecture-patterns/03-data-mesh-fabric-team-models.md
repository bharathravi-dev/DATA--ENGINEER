# 03 · Data Mesh, Data Fabric and Team Models ⭐⭐

> Lab: [lab_03_data_mesh_products.py](project/labs/lab_03_data_mesh_products.py), tool: [mesh_policy.py](project/mesh_policy.py), products: [products/](project/products/)

## 1. The problem data mesh answers

FoodRun at 300 engineers has one central data team of 12. Every domain (orders, riders, payments, marketing) files tickets with them. The queue is 9 weeks long. The central team doesn't understand payments data as well as the payments team does, so it builds the wrong thing slowly. That is an **organisational bottleneck**, and better tools don't fix it.

## 2. Data mesh: four principles (Zhamak Dehghani, 2019)

| Principle | Meaning | In lab 03 |
|---|---|---|
| **Domain ownership** | The team that produces the data owns its analytical data too | `owner: orders-domain-team` |
| **Data as a product** | Owned, documented and discoverable, with SLOs and versions, like an API | the YAML descriptors |
| **Self-serve data platform** | A platform team builds tools so domains don't each reinvent pipelines | `mesh_policy.py`, the catalog, templates (Ch 27) |
| **Federated computational governance** | A few global rules agreed by all domains, **enforced by code** | the checks in `mesh_policy.py` |

The lab's platform checks four products. One fails:

```
[ERROR] payments.settlements: missing required field 'owner'
[ERROR] payments.settlements: version '1.2' is not semantic (MAJOR.MINOR.PATCH)
[ERROR] payments.settlements: output format 'csv' not allowed (use ['delta', 'iceberg'])
[ERROR] payments.settlements: output must be registered in the catalog, not a raw path
[ERROR] payments.settlements: PII column 'bank_account' has no masking policy
[ERROR] payments.settlements: no freshness SLO
[ERROR] payments.settlements: dependency cycle: marketing.campaign_costs -> payments.settlements -> marketing.campaign_costs
```

The platform team wrote the rules once, and the payments team fixed its own product. That is federated governance. The central team doesn't edit the payments team's files.

**What a data product needs (a checklist):** an owner and contact, a description, a schema with PII flags, a version, SLOs (freshness and completeness), an output port registered in the catalog, input lineage, and a classification.

## 3. When mesh is a bad idea

- **Small company.** With fewer than about 5 domain teams, or a data team under about 15 people, mesh adds ceremony without removing a bottleneck.
- **Domains with no data skills.** Ownership without capability produces abandoned products. Fund the people first.
- **No platform.** Without self-serve tooling, mesh becomes N teams each building their own fragile stack.
- **As a rebrand.** Renaming the central team's tables "data products" changes nothing.

Mesh is mostly an operating model. The technology (catalog, policies, templates) supports it but is not the mesh.

## 4. Data fabric

Data fabric is a **technology-led** idea, promoted mostly by analysts and vendors. It is a metadata layer that connects data wherever it lives. It uses active metadata, knowledge graphs, automated integration and virtualisation, so users find and query data without moving it.

| | Data mesh | Data fabric |
|---|---|---|
| Starts from | Organisation (who owns what) | Technology (metadata, automation) |
| Data movement | Domains publish products | Often virtualised or federated queries |
| Governance | Federated, domain-owned | Central, metadata-driven |
| Can they combine? | Yes: a fabric-style catalog and lineage can be mesh's self-serve platform | |

⚠️ VERIFY: "data fabric" means different things in different vendor material (for example, Microsoft Fabric is a product, not this concept). Ask what someone means before comparing.

## 5. Team topologies for data

| Model | How it works | Good when | Watch out for |
|---|---|---|---|
| **Central** | One data team builds everything | Startup; fewer than about 5 domains; standards being set | Queue bottleneck; weak domain knowledge |
| **Hub-and-spoke** | Central platform plus standards (hub); data engineers embedded in domains (spokes) | Mid-size; most companies end here | Embedded people drifting from standards; dual reporting lines |
| **Federated (mesh)** | Domains own end to end; platform team; governance guild | Large, many mature domains | Duplication; inconsistent quality without enforced policy |

**FoodRun's path:**
- Central at 1k orders a day.
- Hub-and-spoke at 100k orders a day: platform team plus embedded engineers in orders and payments.
- Federated for the mature domains at 10M orders a day. Small domains stay served by the hub.

## Interview angle
"Would you implement data mesh here?" Start with the bottleneck, not the buzzword. Ask how many domains there are, whether they have data skills, whether a platform exists, and how long the queue is. If mesh fits, name the four principles and show what "federated governance" means in practice: policies as code that block publishing (lab 03). If it doesn't fit, say hub-and-spoke and explain why.

---

**Next:** [04 · Event-Driven Architecture, Event Sourcing and CQRS](04-event-driven-event-sourcing-cqrs.md)
