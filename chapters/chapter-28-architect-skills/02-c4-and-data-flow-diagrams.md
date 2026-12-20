# 02 · Clear Diagrams: the C4 Model and Data-flow Diagrams ⭐⭐

> Lab: [lab_02_diagrams.py](project/labs/lab_02_diagrams.py) · output: [results](project/results/labs/lab_02_diagrams.txt), [rendered diagrams](project/results/foodrun_diagrams.md) · tool: [diagrams.py](project/tools/diagrams.py)

A diagram is the fastest way to share a design, and the fastest way to confuse people when every box means something different. The **C4 model** (Simon Brown) gives you zoom levels with fixed meanings.

## 1. The four C4 levels

| Level | Shows | Audience | For FoodRun |
|---|---|---|---|
| 1. **Context** | The system as one box, its users and the external systems it talks to | Everyone, including executives | Platform, city ops, Finance, data science, Orders DB, rider app, payment gateway |
| 2. **Container** | The deployable/runnable pieces inside and how they talk (protocol, data) | Engineers, security, ops | CDC connector, Kafka, stream jobs, lakehouse, batch jobs, serving |
| 3. **Component** | Modules inside one container | The team building it | Inside "batch jobs": Silver models, Gold models, reconciliation |
| 4. **Code** | Classes and functions | Rarely drawn; the code is the diagram | — |

Most design docs need levels 1 and 2. Draw level 3 only for the container that is new or risky.

## 2. Data-flow diagrams

C4 shows structure. A **data-flow diagram** shows what data moves where, how much, and how sensitive it is. In the lab, thick arrows carry confidential or restricted data, and 10 of 12 flows do. That's where encryption, access control and audit apply (Ch 26), and it's the diagram a security reviewer asks for first.

## 3. Rules that make diagrams useful
- **A title and a legend** on every diagram; one level per diagram.
- **Every box has a name, a type/technology, and an owner.**
- **Every arrow has a label:** what data, which protocol, which direction, and for data flows the volume and classification.
- **No orphan boxes.** If it has no arrows, it isn't part of this design.
- **Same names everywhere.** "Lakehouse" in the diagram, the doc and the code.

## 4. Diagrams as code

The lab keeps one YAML model ([foodrun_platform.yaml](project/models/foodrun_platform.yaml)) and generates all three diagrams from it, so they never disagree. It also checks the model. On the first draft it finds the problems a reviewer would raise:

```
- flow 'events' (Kafka -> Lakehouse): no protocol
- flow 'events' (Kafka -> Lakehouse): no classification
- flow 'Gold': unknown to 'Dashboard'               <- typo: the box is called 'Dashboards'
- container 'Lakehouse' has no owner
- container 'ML platform' has no flows (remove it or draw its connections)
- external system 'Marketing CRM' appears in no context relation
```

The output is Mermaid, which GitHub renders in Markdown. Other diagrams-as-code tools are Structurizr (made for C4), PlantUML with C4-PlantUML, D2, and the Python `diagrams` package. Use a whiteboard tool (Excalidraw, draw.io) for workshops, then move the result into code.

One Mermaid detail the lab hit: labels with brackets, such as `order changes (CDC)`, must be quoted (`-->|"..."|`), or the diagram fails to render.

## 5. Drawing for an audience
- **Executives:** level 1 only, with business words: "orders", "payments", not "Debezium".
- **Engineers:** level 2 with technologies and protocols.
- **Security:** the data-flow diagram with classifications and trust boundaries.
- **On-call:** level 2 with owners and the runbook link for each box.

## Interview angle
"Draw the architecture." Start with a context diagram (users and external systems), then zoom to containers with labelled arrows (data, protocol, volume). Mention C4 by name, say which level you are drawing, and keep one level per picture.

---

**Next:** [03 · Writing Design Docs](03-writing-design-docs.md)
