"""FoodRun's internal documents: the knowledge base for the chapter's RAG labs.
Each document has an id, title, version, audience (public | internal | restricted) and sections.
make_pdfs() renders them as real multi-page PDFs (with running headers, footers, page numbers and a table),
because extracting clean text from PDFs is half the work of RAG."""
from pathlib import Path

DOCS = [
    {"id": "refund-policy", "title": "Customer Refund Policy", "version": "v2 (2026-02-01)", "audience": "public", "sections": [
        ("Eligibility", "Customers can request a refund within 48 hours of the delivery time shown in the app. "
         "Requests after 48 hours are reviewed case by case by the support team and are usually declined."),
        ("Missing or wrong items", "If an item is missing or wrong, the customer receives a refund for that item only. "
         "The customer must upload a photo of the order in the app. Support agents may approve refunds up to Rs 500 "
         "without a supervisor; larger amounts need supervisor approval."),
        ("Late delivery", "If an order arrives more than 30 minutes after the promised time, the customer receives a "
         "voucher worth 20 percent of the order value, capped at Rs 150. Late delivery alone does not qualify for a cash refund."),
        ("Cancelled orders", "If the restaurant cancels, the full amount is refunded automatically to the original payment "
         "method within 5 to 7 business days. Wallet refunds are instant."),
        ("Refund methods", "Refunds go to the original payment method by default. Customers may choose FoodRun Wallet "
         "instead, which credits instantly. Cash on delivery orders are always refunded to the wallet."),
    ]},
    {"id": "refund-policy-v1", "title": "Customer Refund Policy", "version": "v1 (2025-06-01, superseded)", "audience": "public", "sections": [
        ("Eligibility", "Customers can request a refund within 24 hours of delivery."),
        ("Late delivery", "If an order arrives more than 45 minutes late, the customer receives a voucher worth Rs 50."),
        ("Refund methods", "Refunds go to the original payment method within 10 business days."),
    ]},
    {"id": "delivery-sop", "title": "Delivery Partner Operating Procedure", "version": "v3 (2026-01-15)", "audience": "internal", "sections": [
        ("Shift start", "Delivery partners start a shift by marking themselves online in the partner app between 06:00 and 23:30. "
         "The app checks that the insulated bag photo was uploaded in the last 7 days."),
        ("Pickup", "At the restaurant the partner verifies the order number and the number of bags. If the food is not ready "
         "within 15 minutes of arrival, the partner can mark the order as delayed by restaurant, which pauses the delivery timer."),
        ("Contactless delivery", "For contactless delivery the partner leaves the order at the door, takes a photo, and "
         "marks it delivered. The photo is kept for 30 days and then deleted."),
        ("Cash on delivery", "Partners may carry at most Rs 5,000 in cash. Above that limit the app blocks new cash orders "
         "until the partner deposits cash at a hub or through UPI."),
        ("Incidents", "Road accidents are reported in the app with the SOS button, which alerts the safety team within "
         "one minute. Partners are insured for accidents during active orders and for 30 minutes after the last delivery."),
    ]},
    {"id": "restaurant-onboarding", "title": "Restaurant Onboarding Guide", "version": "v2 (2025-11-20)", "audience": "internal", "sections": [
        ("Documents", "A restaurant needs a valid FSSAI licence, a GST registration if turnover is above the threshold, "
         "a PAN card, a cancelled cheque for payouts, and a menu with prices including taxes."),
        ("Commission", "Standard commission is 18 percent of the order value before taxes. Restaurants in their first "
         "90 days pay 12 percent. Commission excludes delivery fees, which FoodRun keeps."),
        ("Payouts", "Payouts are settled weekly every Wednesday for orders delivered up to the previous Sunday, minus "
         "commission, refunds caused by the restaurant, and payment gateway fees of 1.8 percent."),
        ("Ratings", "Restaurants with an average rating below 3.5 over the last 30 days get a quality review. Below 3.0 "
         "for two consecutive months, the restaurant is paused until a re-audit."),
    ]},
    {"id": "data-retention", "title": "Data Retention and Privacy Standard", "version": "v1 (2026-01-05)", "audience": "internal", "sections": [
        ("Scope", "This standard covers customer, partner and restaurant personal data in all FoodRun systems, including "
         "the data lake, warehouse, logs and backups."),
        ("Retention periods", "Order records are kept for 8 years for tax purposes, with customer identifiers pseudonymised "
         "after 2 years. Delivery photos are kept for 30 days. Support chat transcripts are kept for 1 year. Raw clickstream "
         "is kept for 13 months."),
        ("Erasure requests", "Erasure requests are completed within 30 days. Personal fields are deleted from the lake and "
         "warehouse, and the change is made physical by vacuuming old table versions within the same period."),
        ("Access", "Unmasked personal data is available only to the support and privacy teams. Analysts see masked emails "
         "and phone numbers. Access is reviewed every quarter."),
    ]},
    {"id": "finance-close", "title": "Monthly Finance Close Runbook", "version": "v4 (2026-02-10)", "audience": "restricted", "sections": [
        ("Timeline", "The books close on the fifth business day of each month. Data engineering must publish the final "
         "revenue mart by 09:00 on the third business day."),
        ("Reconciliation", "Gross merchandise value in the revenue mart must match payment gateway settlements within 0.1 "
         "percent. Differences above that are investigated before sign-off."),
        ("Escalation", "Escalate close blockers to the finance controller, Priya Menon, at priya.menon@example.com or "
         "+91 98450 12345, and to the data platform on-call."),
    ]},
]

# Golden questions for retrieval evaluation: (question, expected doc id, expected section, phrase the chunk must contain).
# Worded the way customers and agents ask, not the way the documents are written.
GOLDEN = [
    ("How long after delivery can someone still ask for their money back?", "refund-policy", "Eligibility", "48 hours"),
    ("My dinner showed up 40 minutes after the promised time, what do I get?", "refund-policy", "Late delivery", "20 percent"),
    ("Up to what amount can an agent approve a refund on their own?", "refund-policy", "Missing or wrong items", "Rs 500"),
    ("The restaurant cancelled my order. When does the money come back?", "refund-policy", "Cancelled orders", "5 to 7 business days"),
    ("I paid cash. Where does my refund go?", "refund-policy", "Refund methods", "always refunded to the wallet"),
    ("What hours can riders log in for a shift?", "delivery-sop", "Shift start", "06:00 and 23:30"),
    ("The kitchen is slow and the food isn't ready, what should the rider do?", "delivery-sop", "Pickup", "15 minutes of arrival"),
    ("How long do we keep the photo taken at the door?", "delivery-sop", "Contactless delivery", "kept for 30 days"),
    ("How much cash can a rider hold?", "delivery-sop", "Cash on delivery", "Rs 5,000"),
    ("Is a rider covered by insurance on the way home after the last drop?", "delivery-sop", "Incidents", "30 minutes after the last delivery"),
    ("What licences does a new restaurant partner need?", "restaurant-onboarding", "Documents", "FSSAI"),
    ("What percentage do we charge a restaurant in its first three months?", "restaurant-onboarding", "Commission", "12 percent"),
    ("Which day of the week are restaurants paid?", "restaurant-onboarding", "Payouts", "every Wednesday"),
    ("When does a restaurant get a quality review?", "restaurant-onboarding", "Ratings", "below 3.5"),
    ("How many years are order records retained?", "data-retention", "Retention periods", "8 years"),
    ("What is the deadline for deleting a customer's personal data on request?", "data-retention", "Erasure requests", "within 30 days"),
    ("Who is allowed to see customers' real phone numbers?", "data-retention", "Access", "support and privacy teams"),
    ("By when must the revenue numbers be final at month end?", "finance-close", "Timeline", "third business day"),
    ("How much difference between GMV and gateway settlements is acceptable?", "finance-close", "Reconciliation", "0.1"),
    ("What fee does the payment gateway take from restaurant payouts?", "restaurant-onboarding", "Payouts", "1.8 percent"),
]

# Questions the documents can't answer: the assistant should say it doesn't know.
UNANSWERABLE = ["Do you deliver alcohol?", "What is the CEO's salary?", "Can I pay with cryptocurrency?"]


def make_pdfs(out_dir):
    """Render each document as a PDF with a running header, footer with page numbers, and (for onboarding) a table."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A6
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    paths = []
    for d in DOCS:
        path = out_dir / f"{d['id']}.pdf"

        def header_footer(canvas, doc, d=d):
            canvas.saveState()
            canvas.setFont("Helvetica", 6)
            canvas.drawString(20, A6[1] - 14, f"FoodRun Internal | {d['title']} | {d['version']}")
            canvas.drawString(20, 10, f"Confidential: {d['audience']}    Page {doc.page}")
            canvas.restoreState()

        story = [Paragraph(d["title"], styles["Title"]), Paragraph(f"Version {d['version']}", styles["Normal"]), Spacer(1, 8)]
        for heading, text in d["sections"]:
            story += [Paragraph(heading, styles["Heading2"]), Paragraph(text, styles["BodyText"]), Spacer(1, 6)]
        if d["id"] == "restaurant-onboarding":
            t = Table([["Tier", "Commission", "Period"], ["New", "12%", "first 90 days"], ["Standard", "18%", "after 90 days"]])
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
            story += [Paragraph("Commission table", styles["Heading2"]), t]
        SimpleDocTemplate(str(path), pagesize=A6, topMargin=30, bottomMargin=30, leftMargin=20, rightMargin=20).build(
            story, onFirstPage=header_footer, onLaterPages=header_footer)
        paths.append(path)
    return paths
