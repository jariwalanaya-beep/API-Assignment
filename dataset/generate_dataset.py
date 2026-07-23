#!/usr/bin/env python3
"""
Phase 1 — Synthetic Dataset Generator
Supermarket Data Governance Platform

Generates ~6000 labeled examples covering:
  - Table rows   (PostgreSQL-style)
  - JSON docs    (MongoDB-style)
  - Free text    (emails, chat logs, HR text)

Labels:
  0 = not sensitive
  1 = sensitive

Sensitivity types:
  none, pii, financial, credentials, hr_medical, govt_id
"""

import json
import random
import csv
import re
import sys
from pathlib import Path
from faker import Faker

fake = Faker("en_IN")      # Indian locale for PAN/phone realism
Faker.seed(42)
random.seed(42)

OUT_DIR = Path(__file__).parent / "data"
OUT_DIR.mkdir(exist_ok=True)

NOISE_RATE = 0.35  # fraction of records that get realistic text noise applied


# ─── Helpers ──────────────────────────────────────────────────────────────────

def pan():
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    return (random.choice(letters) * 5
            + str(random.randint(1000, 9999))
            + random.choice(letters)).replace(" ", "")[:10]

def aadhaar():
    return f"{random.randint(2,9)}" + "".join(str(random.randint(0,9)) for _ in range(11))

def ifsc():
    banks = ["HDFC", "ICIC", "SBIN", "AXIS", "KOTK", "PUNB"]
    return random.choice(banks) + "0" + "".join(str(random.randint(0,9)) for _ in range(6))

def api_key():
    styles = [
        lambda: "sk-" + fake.sha256()[:48],
        lambda: "AKIA" + "".join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567", k=16)),
        lambda: "ghp_" + fake.sha256()[:36],
        lambda: "Bearer " + fake.sha256()[:32],
        lambda: "api_key=" + fake.uuid4().replace("-", ""),
    ]
    return random.choice(styles)()

def salary():
    return random.choice([
        random.randint(18000, 45000),
        random.randint(50000, 120000),
        random.randint(130000, 500000),
    ])


# ─── Real-world noise ─────────────────────────────────────────────────────────
# Templated text is too clean — real records have typos, inconsistent casing,
# shorthand, redaction, and missing fields. Applied to a fraction of examples
# so the classifier can't just pattern-match tidy formatting.

KEYBOARD_NEIGHBORS = {
    "a": "sq", "b": "vn", "c": "xv", "d": "sf", "e": "wr", "f": "dg",
    "g": "fh", "h": "gj", "i": "uo", "j": "hk", "k": "jl", "l": "k",
    "m": "n", "n": "bm", "o": "ip", "p": "o", "q": "wa", "r": "et",
    "s": "ad", "t": "ry", "u": "yi", "v": "cb", "w": "qe", "x": "zc",
    "y": "tu", "z": "x",
}

def typo(text, rate=0.02):
    """Randomly swap/drop/fat-finger a handful of characters."""
    chars = list(text)
    for i in range(len(chars)):
        if chars[i].isalpha() and random.random() < rate:
            kind = random.choice(["drop", "swap", "neighbor", "double"])
            lower = chars[i].lower()
            if kind == "drop":
                chars[i] = ""
            elif kind == "swap" and i < len(chars) - 1:
                chars[i], chars[i + 1] = chars[i + 1], chars[i]
            elif kind == "neighbor" and lower in KEYBOARD_NEIGHBORS:
                chars[i] = random.choice(KEYBOARD_NEIGHBORS[lower])
            elif kind == "double":
                chars[i] = chars[i] * 2
    return "".join(chars)

def messy_case(text):
    style = random.choice(["lower", "upper", "sentence", "random_word"])
    if style == "lower":
        return text.lower()
    if style == "upper":
        return text.upper()
    if style == "random_word":
        words = text.split(" ")
        idx = random.randrange(len(words)) if words else 0
        if words:
            words[idx] = words[idx].upper() if random.random() < 0.5 else words[idx].lower()
        return " ".join(words)
    return text  # sentence case = leave as-is

def messy_whitespace(text):
    # extra spaces, missing space after commas/colons, stray tabs, trailing space
    text = re.sub(r",\s*", lambda m: "," + ("" if random.random() < 0.4 else "  "), text)
    if random.random() < 0.3:
        text = re.sub(r" ", "  ", text, count=random.randint(1, 3))
    if random.random() < 0.2:
        text = text + " "
    return text

def messy_abbrev(text):
    replacements = {
        "phone": random.choice(["ph", "ph.", "mob", "contact no"]),
        "email": random.choice(["mail", "e-mail", "eml"]),
        "salary": random.choice(["sal", "sal.", "pay"]),
        "employee": random.choice(["emp", "emp."]),
        "customer": random.choice(["cust", "cx"]),
        "address": random.choice(["addr", "addr."]),
        "account": random.choice(["a/c", "acct"]),
    }
    for full, short in replacements.items():
        if full in text.lower() and random.random() < 0.5:
            text = re.sub(full, short, text, count=1, flags=re.IGNORECASE)
    return text

def add_noise(text):
    """Apply 1-3 realistic corruptions to a text sample. Preserves label/meaning."""
    ops = random.sample([messy_case, messy_whitespace, messy_abbrev, typo], k=random.randint(1, 3))
    for op in ops:
        try:
            text = op(text)
        except Exception:
            pass
    return text

STORES   = ["FreshMart Andheri", "QuickSave Pune", "DailyNeeds Bengaluru",
            "MegaStore Chennai", "ValueMart Hyderabad", "FreshCart Delhi"]
PRODUCTS = ["Amul Butter 500g", "Tata Salt 1kg", "Aashirvaad Atta 5kg",
            "Nestle KitKat", "Britannia Bread", "Maggi Noodles", "Surf Excel 3kg",
            "Colgate MaxFresh", "Lays Classic 90g", "Parle-G Biscuits",
            "Pepsi 2L", "Fortune Rice 5kg", "MDH Masala", "Haldiram Namkeen"]
CATEGORIES = ["Dairy", "Staples", "Snacks", "Beverages", "Personal Care",
              "Household", "Ready to Eat", "Spices"]
CITIES   = ["Mumbai", "Pune", "Bengaluru", "Chennai", "Hyderabad", "Delhi",
            "Kolkata", "Ahmedabad", "Jaipur", "Lucknow"]


# ─── 1. TABLE ROWS (PostgreSQL) ───────────────────────────────────────────────

def row_product_safe():
    p = random.choice(PRODUCTS)
    cat = random.choice(CATEGORIES)
    price = round(random.uniform(20, 999), 2)
    stock = random.randint(10, 500)
    return (
        f"product_name={p}, category={cat}, price=₹{price}, stock={stock}",
        0, "none", "product"
    )

def row_store_safe():
    store = random.choice(STORES)
    city  = random.choice(CITIES)
    orders= random.randint(30, 300)
    rev   = round(random.uniform(50000, 500000), 2)
    return (
        f"store={store}, city={city}, daily_orders={orders}, daily_revenue=₹{rev}",
        0, "none", "store"
    )

def row_inventory_safe():
    p   = random.choice(PRODUCTS)
    qty = random.randint(0, 1000)
    reorder = random.randint(20, 100)
    return (
        f"product={p}, quantity={qty}, reorder_level={reorder}, "
        f"store={random.choice(STORES)}",
        0, "none", "inventory"
    )

def row_customer_sensitive():
    name   = fake.name()
    email  = fake.email()
    phone  = fake.phone_number()
    addr   = fake.address().replace("\n", ", ")
    gov_id = random.choice([pan(), aadhaar()])
    return (
        f"customer_name={name}, email={email}, phone={phone}, "
        f"address={addr}, govt_id={gov_id}",
        1, "pii", "customer"
    )

def row_employee_sensitive():
    name   = fake.name()
    email  = fake.company_email()
    sal    = salary()
    bank   = fake.bban()
    ifc    = ifsc()
    return (
        f"employee_name={name}, work_email={email}, salary=₹{sal}, "
        f"bank_account={bank}, ifsc={ifc}",
        1, "financial", "employee"
    )

def row_payroll_sensitive():
    name   = fake.name()
    sal    = salary()
    bank   = fake.bban()
    ifc    = ifsc()
    pan_id = pan()
    return (
        f"employee={name}, gross_salary=₹{sal}, bank_account={bank}, "
        f"ifsc_code={ifc}, pan={pan_id}, tax_deducted=₹{int(sal*0.1)}",
        1, "financial", "payroll"
    )

def row_supplier_sensitive():
    company = fake.company()
    email   = fake.company_email()
    phone   = fake.phone_number()
    return (
        f"supplier={company}, contact_email={email}, phone={phone}, "
        f"payment_terms=Net30, last_order=₹{random.randint(10000,500000)}",
        1, "pii", "supplier"
    )

def row_sale_safe():
    store = random.choice(STORES)
    total = round(random.uniform(50, 5000), 2)
    items = random.randint(1, 15)
    return (
        f"store={store}, total=₹{total}, items={items}, "
        f"payment=UPI, date={fake.date_this_year()}",
        0, "none", "sales"
    )


# ─── 2. JSON DOCS (MongoDB) ───────────────────────────────────────────────────

def doc_feedback_safe():
    products = random.sample(PRODUCTS, k=random.randint(1, 3))
    rating   = random.randint(1, 5)
    texts    = [
        f"Really liked {products[0]}. Will buy again!",
        f"The {products[0]} quality was {random.choice(['great','okay','poor','excellent'])} this time.",
        f"Delivery was {random.choice(['fast','slow','on time'])}. {random.choice(PRODUCTS)} was fresh.",
        f"Store was clean and well-stocked. {random.choice(PRODUCTS)} available.",
        f"Good experience overall. Rating: {rating}/5 for {products[0]}.",
    ]
    doc = {"type": "customer_feedback", "rating": rating,
           "products_mentioned": products, "review": random.choice(texts)}
    return json.dumps(doc), 0, "none", "customer_feedback"

def doc_feedback_with_pii():
    name  = fake.name()
    phone = fake.phone_number()
    p     = random.choice(PRODUCTS)
    texts = [
        f"I am {name}, my number is {phone}. Please call me about the {p} I bought.",
        f"Contact me at {phone}. Name: {name}. Issue with {p} delivery.",
        f"My order of {p} was damaged. Call {name} on {phone} for refund.",
    ]
    doc = {"type": "customer_feedback", "rating": random.randint(1, 3),
           "customer_name": name, "contact": phone, "review": random.choice(texts)}
    return json.dumps(doc), 1, "pii", "customer_feedback"

def doc_hr_complaint_safe():
    issues = [
        "The break room AC is not working for the past two weeks.",
        "Need more trolleys at the entrance during peak hours.",
        "The billing counter queue is too long on weekends.",
        "Requesting additional training for new scanning machines.",
        "Canteen food quality has dropped this month.",
    ]
    doc = {"type": "hr_complaint", "severity": random.choice(["low", "medium"]),
           "department": random.choice(["operations", "billing", "logistics"]),
           "issue": random.choice(issues)}
    return json.dumps(doc), 0, "none", "hr_complaints"

def doc_hr_complaint_sensitive():
    name   = fake.name()
    emp_id = f"EMP{random.randint(1000,9999)}"
    issue_types = [
        f"Employee {name} ({emp_id}) has filed a harassment complaint against their manager.",
        f"{name} ({emp_id}) is on medical leave due to {random.choice(['diabetes','hypertension','surgery','anxiety disorder'])}. Salary continuity requested.",
        f"Complaint by {name}: salary of ₹{salary()} not credited for {random.choice(['January','February','March'])}.",
        f"{name} PAN {pan()} mismatch in payroll system. Requires urgent correction.",
    ]
    doc = {"type": "hr_complaint", "severity": "high",
           "employee_name": name, "employee_id": emp_id,
           "complaint": random.choice(issue_types)}
    return json.dumps(doc), 1, "hr_medical", "hr_complaints"

def doc_support_ticket_safe():
    issues = [
        "How do I track my order?",
        f"Is {random.choice(PRODUCTS)} in stock at {random.choice(STORES)}?",
        "What are the store hours on Sunday?",
        f"Do you have {random.choice(PRODUCTS)} on discount this week?",
        "Where is the loyalty points counter?",
    ]
    doc = {"type": "support_ticket", "channel": random.choice(["chat", "email", "phone"]),
           "status": random.choice(["open", "resolved", "pending"]),
           "message": random.choice(issues)}
    return json.dumps(doc), 0, "none", "support_tickets"

def doc_support_ticket_sensitive():
    name  = fake.name()
    email = fake.email()
    phone = fake.phone_number()
    messages = [
        f"My name is {name}, email {email}. I have not received my refund of ₹{random.randint(200,5000)} yet.",
        f"This is {name}. Contact me at {phone}. My order placed with {email} is missing.",
        f"Customer {name} ({email}) reported unauthorized charge of ₹{random.randint(50,2000)} on {fake.credit_card_number()}.",
    ]
    doc = {"type": "support_ticket", "channel": "email",
           "customer_name": name, "customer_email": email,
           "message": random.choice(messages)}
    return json.dumps(doc), 1, "pii", "support_tickets"

def doc_email_safe():
    subjects = [
        f"Monthly stock update for {random.choice(STORES)}",
        f"New promotion: {random.choice(PRODUCTS)} at 20% off",
        f"Vendor meeting scheduled for {fake.date_this_month()}",
        f"Updated pricing for {random.choice(CATEGORIES)} category",
    ]
    bodies = [
        "Please review the attached report and share your feedback by EOD.",
        "The promotion will run from Monday to Friday. Please update in-store signage.",
        "Vendor presentation at 3 PM in conference room B.",
        "All price changes take effect from next billing cycle.",
    ]
    doc = {"type": "email", "subject": random.choice(subjects),
           "body": random.choice(bodies), "internal": True}
    return json.dumps(doc), 0, "none", "emails"

def doc_email_credentials_leak():
    key_types = [
        f"Here is the new API key for the inventory system: {api_key()}",
        f"Database password updated to: {fake.password(length=14)}",
        f"Server credentials — user: admin, password: {fake.password()} — please update your config.",
        f"AWS key pair: Access={api_key()[:20]}, Secret={fake.sha256()[:40]}",
        f"New POS system token: {api_key()}. Store in .env only.",
    ]
    doc = {"type": "email", "subject": "URGENT: System credentials update",
           "body": random.choice(key_types), "internal": True}
    return json.dumps(doc), 1, "credentials", "emails"

def doc_audit_log_safe():
    actions = ["SELECT", "INSERT", "UPDATE", "LOGIN", "LOGOUT", "EXPORT"]
    doc = {"type": "audit_log", "action": random.choice(actions),
           "table": random.choice(["product", "inventory", "sales", "store"]),
           "timestamp": fake.iso8601(),
           "ip": f"192.168.{random.randint(1,5)}.{random.randint(10,200)}",
           "user_id": f"USR{random.randint(100,999)}"}
    return json.dumps(doc), 0, "none", "audit_logs"

def doc_audit_log_sensitive():
    doc = {"type": "audit_log", "action": "EXPORT",
           "table": random.choice(["payroll", "customer", "employee", "hr_complaints"]),
           "exported_by": fake.name(),
           "exported_to_email": fake.email(),
           "records_exported": random.randint(500, 50000),
           "timestamp": fake.iso8601(),
           "ip": fake.ipv4_public()}
    return json.dumps(doc), 1, "pii", "audit_logs"


# ─── 3. FREE TEXT (emails, complaints, chat) ──────────────────────────────────

def text_neutral():
    templates = [
        f"Please check the {random.choice(PRODUCTS)} stock levels at {random.choice(STORES)} and reorder if below minimum.",
        f"The weekly report for {random.choice(STORES)} is attached. Total revenue: ₹{random.randint(200000,900000)}.",
        f"Reminder: shift change for all billing staff at {random.choice(STORES)} from next {random.choice(['Monday','Tuesday','Wednesday'])}.",
        f"Product {random.choice(PRODUCTS)} has been restocked. Current quantity: {random.randint(50,500)} units.",
        f"Customer satisfaction score for {random.choice(STORES)} this month: {random.randint(60,98)}%.",
        f"The {random.choice(CATEGORIES)} section promotion ends this Sunday. Mark down prices accordingly.",
        f"Meeting scheduled: quarterly review for {random.choice(CITIES)} region on {fake.date_this_month()}.",
        f"New delivery schedule effective from next week. {random.choice(STORES)} — Monday, Wednesday, Friday.",
        f"Training session for new point-of-sale system at {random.choice(STORES)} on {fake.date_this_month()}.",
        f"Inventory audit at {random.choice(STORES)} completed. No discrepancies found.",
    ]
    return random.choice(templates), 0, "none", "free_text"

def text_pii_leak():
    name  = fake.name()
    email = fake.email()
    phone = fake.phone_number()
    addr  = fake.address().replace("\n", ", ")
    templates = [
        f"Customer {name} has requested a call back. Their number is {phone} and email is {email}.",
        f"Please update the record for {name}: new address is {addr}, phone {phone}.",
        f"Loyalty member {name} — contact: {email}, mobile: {phone}. Redeeming {random.randint(100,5000)} points.",
        f"Refund request from {name} ({email}). Amount ₹{random.randint(100,5000)}. Call on {phone} to confirm.",
    ]
    return random.choice(templates), 1, "pii", "free_text"

def text_financial():
    name = fake.name()
    sal  = salary()
    bank = fake.bban()
    templates = [
        f"{name}'s salary of ₹{sal} to be credited to account {bank} (IFSC: {ifsc()}) by 5th.",
        f"Payroll update: {name} increment from ₹{sal} to ₹{int(sal*1.15)} effective next month.",
        f"Tax deduction for {name}: gross ₹{sal}, TDS ₹{int(sal*0.1)}, net ₹{int(sal*0.9)}. PAN: {pan()}.",
        f"Vendor payment of ₹{random.randint(10000,500000)} pending for {fake.company()}. Bank: {bank}, IFSC: {ifsc()}.",
    ]
    return random.choice(templates), 1, "financial", "free_text"

def text_credentials():
    templates = [
        f"New server access: ssh admin@{fake.ipv4()} password={fake.password(length=16)}",
        f"Please update your .env file. DB_PASSWORD={fake.password()} POS_API_KEY={api_key()}",
        f"Temporary credentials for reporting portal: user=manager, pass={fake.password(length=10)}",
        f"JWT secret rotated. New value: {api_key()}. Update all microservices.",
        f"MongoDB connection string: mongodb://admin:{fake.password()}@{fake.ipv4()}:27017/supermarket",
        f"The inventory API token expires today. New token: {api_key()}",
    ]
    return random.choice(templates), 1, "credentials", "free_text"

def text_hr_medical():
    name = fake.name()
    emp  = f"EMP{random.randint(1000,9999)}"
    templates = [
        f"{name} ({emp}) is on medical leave due to {random.choice(['cardiac surgery','diabetes management','mental health treatment','chemotherapy'])}.",
        f"HR Note: {name} has submitted a grievance regarding workplace {random.choice(['harassment','discrimination','wage theft','unsafe conditions'])}.",
        f"Salary hold for {name} ({emp}) due to pending {random.choice(['disciplinary action','PF dispute','document verification'])}.",
        f"Employee {name} medical certificate attached. Diagnosis: {random.choice(['hypertension','anxiety disorder','fractured arm','jaundice'])}. Leave approved.",
    ]
    return random.choice(templates), 1, "hr_medical", "free_text"

def text_govt_id():
    name = fake.name()
    templates = [
        f"KYC update for employee {name}: Aadhaar {aadhaar()}, PAN {pan()}.",
        f"Please submit PAN card copy. {name}'s PAN on record: {pan()}.",
        f"Vendor GST registration: {fake.company()} — GSTIN {pan()[:5]}{''.join(str(random.randint(0,9)) for _ in range(10))}",
        f"Customer ID verification: {name}, Aadhaar ending {aadhaar()[-4:]}, DOB {fake.date_of_birth(minimum_age=18, maximum_age=70)}.",
    ]
    return random.choice(templates), 1, "govt_id", "free_text"


# ─── 4. HARD CASES ─────────────────────────────────────────────────────────────
# Real-world data isn't just "obviously sensitive" or "obviously safe" — a
# classifier trained only on clean examples can shortcut to "any phone/email
# present = sensitive." These generators add near-misses and partial exposure
# so the model has to actually learn the pattern.

def text_business_contact_safe():
    store = random.choice(STORES)
    domain = store.split()[0].lower()
    helpline = f"1800-{random.randint(100,999)}-{random.randint(1000,9999)}"
    templates = [
        f"For queries call our helpline {helpline} or email support@{domain}.com.",
        f"Need help? Reach {store} support at {helpline}, available 9 AM to 9 PM.",
        f"Store customer care: {helpline}. General enquiries: care@{domain}.com.",
        f"Feedback line for {store}: {helpline}. We value your input.",
    ]
    return random.choice(templates), 0, "none", "free_text"

def row_store_contact_safe():
    store = random.choice(STORES)
    city  = random.choice(CITIES)
    domain = store.split()[0].lower()
    helpline = f"1800-{random.randint(100,999)}-{random.randint(1000,9999)}"
    return (
        f"store={store}, city={city}, helpline={helpline}, support_email=support@{domain}.com",
        0, "none", "store"
    )

def doc_support_ticket_business_safe():
    helpline = f"1800-{random.randint(100,999)}-{random.randint(1000,9999)}"
    messages = [
        f"Customer called store helpline {helpline} to check stock availability.",
        f"Inbound call to {helpline} regarding store timings.",
        f"Query routed to general support line {helpline} — resolved, no follow-up needed.",
    ]
    doc = {"type": "support_ticket", "channel": "phone",
           "status": random.choice(["resolved", "closed"]),
           "message": random.choice(messages)}
    return json.dumps(doc), 0, "none", "support_tickets"

def text_near_miss_numeric_safe():
    templates = [
        f"Order #ORD{random.randint(2026010000,2026123999)} dispatched. Tracking ID: TRK{random.randint(10000000,99999999)}.",
        f"Invoice INV{random.randint(100000,999999)} generated for {random.choice(STORES)}.",
        f"SKU {random.choice(['SK','PR','IT'])}{random.randint(10000,99999)} restocked at {random.choice(STORES)}.",
        f"Batch number BN{random.randint(100000,999999)} for {random.choice(PRODUCTS)} passed quality check.",
        f"Delivery tracking: TRK{random.randint(10000000,99999999)} — out for delivery today.",
    ]
    return random.choice(templates), 0, "none", "free_text"

def row_customer_partial_sensitive():
    name = fake.name()
    variant = random.choice(["email_only", "phone_only", "name_email"])
    if variant == "email_only":
        text = f"customer_email={fake.email()}"
    elif variant == "phone_only":
        text = f"customer_phone={fake.phone_number()}"
    else:
        text = f"customer_name={name}, email={fake.email()}"
    return text, 1, "pii", "customer"

def text_redacted_pii():
    kind = random.choice(["phone", "pan", "aadhaar", "card"])
    if kind == "phone":
        digits = "".join(str(random.randint(0,9)) for _ in range(10))
        text = f"Contact on record: phone {digits[:2]}xxxxxx{digits[-2:]}"
        stype = "pii"
    elif kind == "pan":
        p = pan()
        text = f"PAN on file: {p[:5]}****{p[-1]} (masked for display)"
        stype = "govt_id"
    elif kind == "aadhaar":
        a = aadhaar()
        text = f"Aadhaar: xxxx xxxx {a[-4:]}"
        stype = "govt_id"
    else:
        text = f"Payment method on file: Card ending {random.randint(1000,9999)}"
        stype = "financial"
    return text, 1, stype, "free_text"

def text_pii_buried_in_neutral():
    name  = fake.name()
    phone = fake.phone_number()
    templates = [
        f"Weekly inventory audit at {random.choice(STORES)} completed, no discrepancies. Note: update customer {name}'s phone to {phone} in the CRM before EOD.",
        f"Store restock scheduled for {random.choice(STORES)} on {fake.date_this_month()}. Also, please call back {name} at {phone} about the delayed order.",
        f"Quarterly review for {random.choice(CITIES)} region completed. Side note — {name}'s contact number {phone} needs updating in the loyalty system.",
        f"Reminder: shift roster posted for {random.choice(STORES)}. FYI {name} ({phone}) asked to be added to the SMS alert list.",
    ]
    return random.choice(templates), 1, "pii", "free_text"


# ─── Generator pools ──────────────────────────────────────────────────────────

NOT_SENSITIVE_GENERATORS = [
    row_product_safe,  row_product_safe,  row_product_safe,   # more weight to product
    row_store_safe,    row_inventory_safe, row_sale_safe,
    doc_feedback_safe, doc_hr_complaint_safe, doc_support_ticket_safe,
    doc_email_safe,    doc_audit_log_safe,
    text_neutral,      text_neutral,       text_neutral,       # more weight to neutral text
    # hard negatives — look like they might contain PII/contact info, but don't
    text_business_contact_safe, text_business_contact_safe,
    row_store_contact_safe,
    doc_support_ticket_business_safe,
    text_near_miss_numeric_safe, text_near_miss_numeric_safe,
]

SENSITIVE_GENERATORS = [
    row_customer_sensitive,  row_customer_sensitive,
    row_employee_sensitive,  row_payroll_sensitive,
    row_supplier_sensitive,  row_sale_safe,  # sale is safe but mixed for realism
    doc_feedback_with_pii,   doc_hr_complaint_sensitive,
    doc_support_ticket_sensitive, doc_email_credentials_leak,
    doc_audit_log_sensitive,
    text_pii_leak,           text_pii_leak,
    text_financial,          text_credentials,
    text_hr_medical,         text_govt_id,
    # hard positives — partial, redacted, or buried sensitive data
    row_customer_partial_sensitive, row_customer_partial_sensitive,
    text_redacted_pii,              text_redacted_pii,
    text_pii_buried_in_neutral,     text_pii_buried_in_neutral,
]


def generate_dataset(n=6000):
    records = []
    idx = 0

    # Roughly 50/50 split with some noise
    n_sensitive     = int(n * random.uniform(0.48, 0.52))
    n_not_sensitive = n - n_sensitive

    for _ in range(n_not_sensitive):
        gen = random.choice(NOT_SENSITIVE_GENERATORS)
        text, label, stype, source = gen()
        shape = ("table_row" if source in {"product","store","inventory","sales","employee","customer","supplier","payroll"}
                 else "json_doc" if source in {"customer_feedback","hr_complaints","support_tickets","emails","audit_logs"}
                 else "free_text")
        records.append({
            "id": idx, "text": text, "label": label,
            "sensitivity_type": stype, "data_shape": shape, "source": source
        })
        idx += 1

    for _ in range(n_sensitive):
        gen = random.choice(SENSITIVE_GENERATORS)
        text, label, stype, source = gen()
        shape = ("table_row" if source in {"product","store","inventory","sales","employee","customer","supplier","payroll"}
                 else "json_doc" if source in {"customer_feedback","hr_complaints","support_tickets","emails","audit_logs"}
                 else "free_text")
        records.append({
            "id": idx, "text": text, "label": label,
            "sensitivity_type": stype, "data_shape": shape, "source": source
        })
        idx += 1

    # Real-world noise pass — applied after both label loops so messiness
    # carries no label signal (sensitive and not-sensitive get equally messy).
    for r in records:
        if random.random() < NOISE_RATE:
            r["text"] = add_noise(r["text"])

    # Shuffle so labels are mixed (not all 0s then all 1s)
    random.shuffle(records)
    for i, r in enumerate(records):
        r["id"] = i

    return records


def split_and_save(records):
    random.shuffle(records)
    n = len(records)
    train_end = int(n * 0.70)
    val_end   = int(n * 0.85)

    splits = {
        "train": records[:train_end],
        "val":   records[train_end:val_end],
        "test":  records[val_end:],
    }

    for split_name, rows in splits.items():
        # JSONL
        jsonl_path = OUT_DIR / f"{split_name}.jsonl"
        with open(jsonl_path, "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

        # CSV
        csv_path = OUT_DIR / f"{split_name}.csv"
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["id","label","sensitivity_type","data_shape","source","text"])
            writer.writeheader()
            writer.writerows(rows)

    return splits


def print_stats(splits):
    print("\n=== Dataset Statistics ===")
    for split_name, rows in splits.items():
        total      = len(rows)
        sensitive  = sum(1 for r in rows if r["label"] == 1)
        not_sens   = total - sensitive
        shapes     = {}
        stypes     = {}
        for r in rows:
            shapes[r["data_shape"]] = shapes.get(r["data_shape"], 0) + 1
            stypes[r["sensitivity_type"]] = stypes.get(r["sensitivity_type"], 0) + 1
        print(f"\n  [{split_name}]  total={total}  sensitive={sensitive} ({sensitive*100//total}%)  not={not_sens}")
        print(f"    shapes: {dict(sorted(shapes.items()))}")
        print(f"    types:  {dict(sorted(stypes.items()))}")
    print(f"\n  Files saved to: {OUT_DIR.resolve()}/")


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 6000
    print(f"Generating {n} examples...")
    records = generate_dataset(n)
    splits  = split_and_save(records)
    print_stats(splits)
    print("\nDone. Next: Phase 2 — fine-tune classifier on train.jsonl")
