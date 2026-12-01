import os, re, sqlite3, random, hashlib, hmac, datetime as dt
from typing import Optional
import jwt
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, field_validator

DB = os.getenv("DB_PATH", os.path.join(os.path.dirname(__file__), "vendorflow.db"))
SECRET = os.getenv("SECRET_KEY", "dev-only-change-me")
STATUSES = ["Vendor Registered", "Documents Pending", "Under Verification", "Agreement Pending", "Approved", "Rejected"]
DOCS = ["PAN Document", "GST Certificate", "Bank Details", "Business Registration Certificate", "Service Agreement"]
DOC_ST = ["Not Submitted", "Submitted", "Under Review", "Verified", "Rejected"]
CATS = ["Manufacturing", "Logistics", "IT Services", "Construction", "Retail"]
FU_TYPES = ["Call", "Email", "Meeting", "Document Chase"]
FU_ST = ["Pending", "Completed"]
today = lambda: dt.date.today().isoformat()
now = lambda: dt.datetime.now().isoformat(timespec="seconds")

def conn():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; c.execute("PRAGMA foreign_keys=ON"); return c
def q(sql, a=(), one=False):
    c = conn(); r = [dict(x) for x in c.execute(sql, a).fetchall()]; c.close()
    return (r[0] if r else None) if one else r
def run(sql, a=()):
    c = conn(); cur = c.execute(sql, a); c.commit(); i = cur.lastrowid; c.close(); return i
def hpw(p, salt="vf"): return hashlib.pbkdf2_hmac("sha256", p.encode(), salt.encode(), 50000).hex()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, password_hash TEXT, role TEXT);
CREATE TABLE IF NOT EXISTS vendors(id INTEGER PRIMARY KEY, vendor_code TEXT UNIQUE, business_name TEXT, contact_person TEXT,
 email TEXT, phone TEXT, category TEXT, pan TEXT, gst TEXT, registration_date TEXT, executive_id INTEGER REFERENCES users(id),
 status TEXT, remarks TEXT, approved_at TEXT);
CREATE TABLE IF NOT EXISTS vendor_documents(id INTEGER PRIMARY KEY, vendor_id INTEGER REFERENCES vendors(id) ON DELETE CASCADE,
 doc_type TEXT, status TEXT, rejection_remarks TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS followups(id INTEGER PRIMARY KEY, vendor_id INTEGER REFERENCES vendors(id) ON DELETE CASCADE,
 followup_date TEXT, type TEXT, executive_id INTEGER REFERENCES users(id), status TEXT, notes TEXT, next_followup_date TEXT);
CREATE TABLE IF NOT EXISTS activity_logs(id INTEGER PRIMARY KEY, vendor_id INTEGER REFERENCES vendors(id) ON DELETE CASCADE,
 previous_status TEXT, new_status TEXT, updated_by TEXT, timestamp TEXT, remarks TEXT);
"""

def init_db():
    c = conn(); c.executescript(SCHEMA); c.commit(); c.close()

def seed():
    init_db()
    if q("SELECT 1 FROM users LIMIT 1"): return
    random.seed(7)
    users = [("Asha Admin", "admin@vendorflow.test", "admin"), ("Manoj Manager", "manager@vendorflow.test", "manager"),
             ("Priya Nair", "priya@vendorflow.test", "executive"), ("Rahul Verma", "rahul@vendorflow.test", "executive"),
             ("Sneha Iyer", "sneha@vendorflow.test", "executive")]
    for n, e, r in users: run("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)", (n, e, hpw("Password@123"), r))
    execs = [3, 4, 5]
    names = ["Sundaram Steelworks", "Kaveri Logistics", "Nimbus InfoTech", "Bharat Buildcon", "Lotus Retail Mart", "Hindustan Precision Parts",
             "Swift Cargo Movers", "Pixel Forge Solutions", "Granite Edge Constructions", "Spice Route Traders", "Anvil Engineering Works",
             "BlueDart Freight Lines", "CodeCraft Systems", "Monsoon Infra Projects", "Saffron Superstore", "Vikram Alloys", "Meridian Transport Co",
             "Quantum Byte Services", "Ashoka Civil Works", "Tulsi Home Retail", "Ganga Plastics", "Horizon Haulers", "DataNest Technologies",
             "Pillar & Beam Builders", "Urban Basket Retail", "Kiran Textiles Mills"]
    cats = ["Manufacturing", "Logistics", "IT Services", "Construction", "Retail"]
    cat_of = lambda i: cats[i % 5]
    path = STATUSES[:5]
    for i, n in enumerate(names):
        reg = dt.date.today() - dt.timedelta(days=random.randint(5, 240))
        final = random.choice(["Vendor Registered", "Documents Pending", "Under Verification", "Agreement Pending", "Approved", "Approved", "Approved", "Rejected"])
        ex = random.choice(execs); code = f"VND-{i+1:04d}"
        pan = "TESTP" + f"{random.randint(1000,9999)}" + "X"; gst = f"00TEST{random.randint(1000,9999)}Z1Z5"
        vid = run("INSERT INTO vendors(vendor_code,business_name,contact_person,email,phone,category,pan,gst,registration_date,executive_id,status,remarks) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                  (code, n, f"Contact {i+1}", f"contact{i+1}@{n.split()[0].lower()}.test", f"9{random.randint(100000000,999999999)}", cat_of(i), pan, gst, reg.isoformat(), ex, "Vendor Registered", "TEST DATA"))
        steps = ["Vendor Registered"]
        if final == "Rejected": steps += ["Documents Pending", "Under Verification", "Rejected"][:random.randint(2, 4)]
        else: steps = path[:path.index(final) + 1]
        steps = list(dict.fromkeys(steps)); ts = dt.datetime.combine(reg, dt.time(10, 0)); prev = None
        for s in steps:
            run("INSERT INTO activity_logs(vendor_id,previous_status,new_status,updated_by,timestamp,remarks) VALUES(?,?,?,?,?,?)",
                (vid, prev, s, "System Seed", ts.isoformat(timespec="seconds"), "Seeded"))
            prev = s; ts += dt.timedelta(days=random.randint(2, 9))
        ts = min(ts, dt.datetime.now())
        run("UPDATE vendors SET status=?, approved_at=? WHERE id=?", (steps[-1], ts.isoformat(timespec="seconds") if steps[-1] == "Approved" else None, vid))
        idx = STATUSES.index(steps[-1])
        for d in DOCS:
            st = {0: "Not Submitted", 1: random.choice(["Not Submitted", "Submitted"]), 2: random.choice(["Under Review", "Verified", "Submitted"]),
                  3: random.choice(["Verified", "Verified", "Under Review"]), 4: "Verified", 5: random.choice(["Rejected", "Verified", "Submitted"])}[idx]
            if d == "Service Agreement" and idx < 3: st = "Not Submitted"
            run("INSERT INTO vendor_documents(vendor_id,doc_type,status,rejection_remarks,updated_at) VALUES(?,?,?,?,?)",
                (vid, d, st, "Illegible scan (test)" if st == "Rejected" else None, now()))
        if steps[-1] not in ("Approved", "Rejected") or random.random() < .3:
            for _ in range(random.randint(1, 2)):
                off = random.randint(-14, 10); st = "Completed" if off < -7 and random.random() < .7 else "Pending"
                run("INSERT INTO followups(vendor_id,followup_date,type,executive_id,status,notes,next_followup_date) VALUES(?,?,?,?,?,?,?)",
                    (vid, (dt.date.today() + dt.timedelta(days=off)).isoformat(), random.choice(FU_TYPES), ex, st, "Test follow-up", None))

# ---------- auth ----------
app = FastAPI(title="VendorFlow API")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","), allow_methods=["*"], allow_headers=["*"])

def user(authorization: str = Header(None)):
    try:
        p = jwt.decode((authorization or "").replace("Bearer ", ""), SECRET, algorithms=["HS256"])
        return q("SELECT id,name,email,role FROM users WHERE id=?", (p["sub"],), one=True) or (_ for _ in ()).throw(ValueError())
    except Exception: raise HTTPException(401, "Not authenticated")
def need(u, *roles):
    if u["role"] not in roles: raise HTTPException(403, "Insufficient permissions")

class Login(BaseModel): email: str; password: str
@app.post("/api/auth/login")
def login(b: Login):
    u = q("SELECT * FROM users WHERE email=?", (b.email,), one=True)
    if not u or not hmac.compare_digest(u["password_hash"], hpw(b.password)): raise HTTPException(401, "Invalid email or password")
    tok = jwt.encode({"sub": str(u["id"]), "exp": dt.datetime.utcnow() + dt.timedelta(hours=8)}, SECRET, algorithm="HS256")
    return {"token": tok, "user": {"id": u["id"], "name": u["name"], "email": u["email"], "role": u["role"]}}
@app.get("/api/auth/me")
def me(u=Depends(user)): return u
@app.get("/api/users")
def users(u=Depends(user)): return q("SELECT id,name,email,role FROM users")

# ---------- vendors ----------
class VendorIn(BaseModel):
    business_name: str; contact_person: str; email: str; phone: str; category: str; pan: str; gst: str
    executive_id: int; registration_date: Optional[str] = None; remarks: Optional[str] = ""
    @field_validator("business_name", "contact_person", "pan", "gst")
    @classmethod
    def req(cls, v):
        if not v.strip(): raise ValueError("required")
        return v.strip()
    @field_validator("email")
    @classmethod
    def em(cls, v):
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v): raise ValueError("invalid email")
        return v
    @field_validator("phone")
    @classmethod
    def ph(cls, v):
        if not re.fullmatch(r"[6-9]\d{9}", v): raise ValueError("phone must be 10 digits starting 6-9")
        return v
    @field_validator("category")
    @classmethod
    def ct(cls, v):
        if v not in CATS: raise ValueError(f"category must be one of {CATS}")
        return v

VSEL = "SELECT v.*, u.name AS executive FROM vendors v LEFT JOIN users u ON u.id=v.executive_id"
@app.get("/api/vendors")
def vendors(search: str = "", status: str = "", category: str = "", sort: str = "desc", u=Depends(user)):
    sql, a = VSEL + " WHERE 1=1", []
    if search: sql += " AND (v.business_name LIKE ? OR v.vendor_code LIKE ? OR v.contact_person LIKE ?)"; a += [f"%{search}%"] * 3
    if status: sql += " AND v.status=?"; a.append(status)
    if category: sql += " AND v.category=?"; a.append(category)
    return q(sql + f" ORDER BY v.registration_date {'ASC' if sort == 'asc' else 'DESC'}", a)
@app.get("/api/vendors/{vid}")
def vendor(vid: int, u=Depends(user)):
    v = q(VSEL + " WHERE v.id=?", (vid,), one=True)
    if not v: raise HTTPException(404, "Vendor not found")
    v["documents"] = q("SELECT * FROM vendor_documents WHERE vendor_id=?", (vid,))
    v["timeline"] = q("SELECT * FROM activity_logs WHERE vendor_id=? ORDER BY timestamp DESC, id DESC", (vid,))
    v["followups"] = q("SELECT * FROM followups WHERE vendor_id=? ORDER BY followup_date DESC", (vid,))
    return v
@app.post("/api/vendors", status_code=201)
def add_vendor(b: VendorIn, u=Depends(user)):
    need(u, "admin", "manager")
    code = f"VND-{(q('SELECT COALESCE(MAX(id),0)+1 AS n FROM vendors', one=True)['n']):04d}"
    vid = run("INSERT INTO vendors(vendor_code,business_name,contact_person,email,phone,category,pan,gst,registration_date,executive_id,status,remarks) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
              (code, b.business_name, b.contact_person, b.email, b.phone, b.category, b.pan, b.gst, b.registration_date or today(), b.executive_id, "Vendor Registered", b.remarks))
    for d in DOCS: run("INSERT INTO vendor_documents(vendor_id,doc_type,status,updated_at) VALUES(?,?,?,?)", (vid, d, "Not Submitted", now()))
    run("INSERT INTO activity_logs(vendor_id,previous_status,new_status,updated_by,timestamp,remarks) VALUES(?,?,?,?,?,?)", (vid, None, "Vendor Registered", u["name"], now(), "Vendor created"))
    return vendor(vid, u)
@app.put("/api/vendors/{vid}")
def edit_vendor(vid: int, b: VendorIn, u=Depends(user)):
    need(u, "admin", "manager")
    if not q("SELECT 1 FROM vendors WHERE id=?", (vid,)): raise HTTPException(404, "Vendor not found")
    run("UPDATE vendors SET business_name=?,contact_person=?,email=?,phone=?,category=?,pan=?,gst=?,executive_id=?,remarks=? WHERE id=?",
        (b.business_name, b.contact_person, b.email, b.phone, b.category, b.pan, b.gst, b.executive_id, b.remarks, vid))
    return vendor(vid, u)
@app.delete("/api/vendors/{vid}", status_code=204)
def del_vendor(vid: int, u=Depends(user)):
    need(u, "admin", "manager"); run("DELETE FROM vendors WHERE id=?", (vid,))

class StatusIn(BaseModel): new_status: str; remarks: Optional[str] = ""
@app.put("/api/vendors/{vid}/status")
def set_status(vid: int, b: StatusIn, u=Depends(user)):
    v = q("SELECT * FROM vendors WHERE id=?", (vid,), one=True)
    if not v: raise HTTPException(404, "Vendor not found")
    if b.new_status not in STATUSES: raise HTTPException(422, "Unknown status")
    if b.new_status == v["status"]: raise HTTPException(422, "Vendor is already in this status")
    if v["status"] in ("Approved", "Rejected") and u["role"] == "executive": raise HTTPException(403, "Only managers can reopen a closed vendor")
    if b.new_status == "Rejected" and not (b.remarks or "").strip(): raise HTTPException(422, "Remarks are required when rejecting")
    if b.new_status == "Approved" and q("SELECT 1 FROM vendor_documents WHERE vendor_id=? AND status!='Verified'", (vid,)):
        raise HTTPException(422, "All documents must be Verified before approval")
    run("UPDATE vendors SET status=?, approved_at=? WHERE id=?", (b.new_status, now() if b.new_status == "Approved" else None, vid))
    run("INSERT INTO activity_logs(vendor_id,previous_status,new_status,updated_by,timestamp,remarks) VALUES(?,?,?,?,?,?)", (vid, v["status"], b.new_status, u["name"], now(), b.remarks))
    return vendor(vid, u)

# ---------- documents ----------
@app.get("/api/documents")
def documents(status: str = "", doc_type: str = "", u=Depends(user)):
    sql, a = "SELECT d.*, v.business_name, v.vendor_code FROM vendor_documents d JOIN vendors v ON v.id=d.vendor_id WHERE 1=1", []
    if status: sql += " AND d.status=?"; a.append(status)
    if doc_type: sql += " AND d.doc_type=?"; a.append(doc_type)
    return q(sql + " ORDER BY v.business_name", a)
class DocIn(BaseModel): status: str; rejection_remarks: Optional[str] = None
@app.put("/api/documents/{did}")
def set_doc(did: int, b: DocIn, u=Depends(user)):
    if b.status not in DOC_ST: raise HTTPException(422, "Unknown document status")
    if b.status == "Rejected" and not (b.rejection_remarks or "").strip(): raise HTTPException(422, "Rejection remarks required")
    if not q("SELECT 1 FROM vendor_documents WHERE id=?", (did,)): raise HTTPException(404, "Document not found")
    run("UPDATE vendor_documents SET status=?, rejection_remarks=?, updated_at=? WHERE id=?", (b.status, b.rejection_remarks if b.status == "Rejected" else None, now(), did))
    return q("SELECT * FROM vendor_documents WHERE id=?", (did,), one=True)

# ---------- follow-ups ----------
class FuIn(BaseModel):
    vendor_id: int; followup_date: str; type: str; executive_id: int; status: str = "Pending"; notes: Optional[str] = ""; next_followup_date: Optional[str] = None
    @field_validator("followup_date", "next_followup_date")
    @classmethod
    def d(cls, v):
        if v: dt.date.fromisoformat(v)
        return v
    @field_validator("type")
    @classmethod
    def t(cls, v):
        if v not in FU_TYPES: raise ValueError(f"type must be one of {FU_TYPES}")
        return v
    @field_validator("status")
    @classmethod
    def s(cls, v):
        if v not in FU_ST: raise ValueError(f"status must be one of {FU_ST}")
        return v
FSEL = "SELECT f.*, v.business_name, u.name AS executive, CASE WHEN f.status='Pending' AND f.followup_date < date('now') THEN 1 ELSE 0 END AS overdue FROM followups f JOIN vendors v ON v.id=f.vendor_id LEFT JOIN users u ON u.id=f.executive_id"
@app.get("/api/followups")
def followups(view: str = "", u=Depends(user)):
    w = {"pending": " WHERE f.status='Pending'", "completed": " WHERE f.status='Completed'", "overdue": " WHERE f.status='Pending' AND f.followup_date < date('now')"}.get(view, "")
    return q(FSEL + w + " ORDER BY f.followup_date")
@app.post("/api/followups", status_code=201)
def add_fu(b: FuIn, u=Depends(user)):
    i = run("INSERT INTO followups(vendor_id,followup_date,type,executive_id,status,notes,next_followup_date) VALUES(?,?,?,?,?,?,?)", (b.vendor_id, b.followup_date, b.type, b.executive_id, b.status, b.notes, b.next_followup_date))
    return q(FSEL + " WHERE f.id=?", (i,), one=True)
@app.put("/api/followups/{fid}")
def edit_fu(fid: int, b: FuIn, u=Depends(user)):
    run("UPDATE followups SET vendor_id=?,followup_date=?,type=?,executive_id=?,status=?,notes=?,next_followup_date=? WHERE id=?", (b.vendor_id, b.followup_date, b.type, b.executive_id, b.status, b.notes, b.next_followup_date, fid))
    return q(FSEL + " WHERE f.id=?", (fid,), one=True)
@app.delete("/api/followups/{fid}", status_code=204)
def del_fu(fid: int, u=Depends(user)): run("DELETE FROM followups WHERE id=?", (fid,))

# ---------- analytics ----------
def vfilter(date_from, date_to, category, status):
    w, a = " WHERE 1=1", []
    if date_from: w += " AND registration_date>=?"; a.append(date_from)
    if date_to: w += " AND registration_date<=?"; a.append(date_to)
    if category: w += " AND category=?"; a.append(category)
    if status: w += " AND status=?"; a.append(status)
    return w, a
@app.get("/api/dashboard")
def dashboard(date_from: str = "", date_to: str = "", category: str = "", status: str = "", u=Depends(user)):
    w, a = vfilter(date_from, date_to, category, status)
    base = f"(SELECT * FROM vendors{w})"
    cnt = lambda extra="": q(f"SELECT COUNT(*) n FROM {base} {extra}", a, one=True)["n"]
    tat = q(f"SELECT AVG(julianday(approved_at)-julianday(registration_date)) t FROM {base} WHERE approved_at IS NOT NULL", a, one=True)["t"]
    dp = q(f"SELECT COUNT(*) n FROM vendor_documents WHERE vendor_id IN (SELECT id FROM {base}) AND status!='Verified'", a, one=True)["n"]
    dv = q(f"SELECT COUNT(*) n FROM vendor_documents WHERE vendor_id IN (SELECT id FROM {base}) AND status='Verified'", a, one=True)["n"]
    return {
        "kpis": {"total_vendors": cnt(), "approved": cnt("WHERE status='Approved'"), "pending_onboarding": cnt("WHERE status NOT IN ('Approved','Rejected')"),
                 "rejected": cnt("WHERE status='Rejected'"), "documents_pending": dp, "avg_onboarding_days": round(tat, 1) if tat is not None else None},
        "status_distribution": q(f"SELECT status name, COUNT(*) value FROM {base} GROUP BY status", a),
        "monthly_registrations": q(f"SELECT substr(registration_date,1,7) month, COUNT(*) count FROM {base} GROUP BY month ORDER BY month", a),
        "completion_trend": q(f"SELECT substr(approved_at,1,7) month, COUNT(*) completed FROM {base} WHERE approved_at IS NOT NULL GROUP BY month ORDER BY month", a),
        "documents": {"pending": dp, "completed": dv},
        "category_distribution": q(f"SELECT category name, COUNT(*) value FROM {base} GROUP BY category", a)}
@app.get("/api/analytics")
def analytics(u=Depends(user)):
    tot = q("SELECT COUNT(*) n FROM vendors", one=True)["n"]; dtot = q("SELECT COUNT(*) n FROM vendor_documents", one=True)["n"]
    dver = q("SELECT COUNT(*) n FROM vendor_documents WHERE status='Verified'", one=True)["n"]
    appr = q("SELECT COUNT(*) n FROM vendors WHERE status='Approved'", one=True)["n"]; rej = q("SELECT COUNT(*) n FROM vendors WHERE status='Rejected'", one=True)["n"]
    tat = q("SELECT AVG(julianday(approved_at)-julianday(registration_date)) t FROM vendors WHERE approved_at IS NOT NULL", one=True)["t"]
    pct = lambda x, y: round(100 * x / y, 1) if y else 0
    return {"avg_onboarding_days": round(tat, 1) if tat else None, "doc_verification_rate": pct(dver, dtot),
            "approval_rate": pct(appr, appr + rej), "pending_onboarding": q("SELECT COUNT(*) n FROM vendors WHERE status NOT IN ('Approved','Rejected')", one=True)["n"],
            "overdue_followups": q("SELECT COUNT(*) n FROM followups WHERE status='Pending' AND followup_date<date('now')", one=True)["n"],
            "executive_performance": q("""SELECT u.id, u.name, COUNT(v.id) assigned, SUM(v.status='Approved') approved, SUM(v.status='Rejected') rejected,
               SUM(v.status NOT IN ('Approved','Rejected')) in_progress,
               (SELECT COUNT(*) FROM followups f WHERE f.executive_id=u.id AND f.status='Completed') followups_completed,
               (SELECT COUNT(*) FROM followups f WHERE f.executive_id=u.id AND f.status='Pending' AND f.followup_date<date('now')) followups_overdue
               FROM users u LEFT JOIN vendors v ON v.executive_id=u.id WHERE u.role='executive' GROUP BY u.id"""),
            "monthly_performance": q("SELECT substr(registration_date,1,7) month, COUNT(*) registered, SUM(status='Approved') approved FROM vendors GROUP BY month ORDER BY month")}

@app.get("/api/meta")
def meta(): return {"statuses": STATUSES, "doc_types": DOCS, "doc_statuses": DOC_ST, "categories": CATS, "followup_types": FU_TYPES}
init_db()
