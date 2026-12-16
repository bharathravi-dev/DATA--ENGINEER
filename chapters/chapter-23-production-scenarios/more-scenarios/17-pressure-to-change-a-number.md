# More Scenarios 17: "Just Make the Number Match"

> A senior stakeholder asks you to adjust a metric before a board meeting because "the data is obviously wrong". Behavioural and technical at once: protect trust without being unhelpful.

---

## 1. The answer
- **Listen and get specifics:** which number, compared with what, by how much? Often the two sides use different definitions (gross vs net, order date vs delivery date, time zone).
- **Investigate quickly:** reconcile with the source (scenario 04); check recent changes, late data, filters.
- **If the data is wrong:** fix it through the pipeline, re-run, document the change, and tell everyone who used the old number.
- **If the data is right:** show the reconciliation and the definition; offer the view they need (e.g. a "net of refunds" metric) as a new, clearly named metric, not an edit to the existing one.
- **Never hand-edit a published number** or apply an unexplained adjustment. If the business needs a manual adjustment (e.g. a known accounting correction), record it as an adjustment row with a reason and owner, visible in the report.

## 2. Interview answer shape (STAR)
"Our CFO's team said marketplace GMV was 6% too high a day before a board review. I asked for their comparison, found they used net-of-refunds from finance while our metric was gross, and showed both reconciled within 0.1%. We added a governed net GMV metric to the semantic layer and labelled both on the dashboard. The board deck used net GMV with a footnote, and we added metric definitions to every chart."

## Check yourself
1. What are the two most common reasons two "revenue" numbers differ?
2. Why add a new metric instead of editing the old one?
3. How do you record a legitimate manual adjustment?
