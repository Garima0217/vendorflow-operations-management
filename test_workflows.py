import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from fastapi.testclient import TestClient
import app as A
A.seed(); c = TestClient(A.app)
def login(e):
    r = c.post("/api/auth/login", json={"email": e, "password": "Password@123"}); assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}
H = login("manager@vendorflow.test")
assert c.post("/api/auth/login", json={"email": "manager@vendorflow.test", "password": "bad"}).status_code == 401
assert c.get("/api/vendors").status_code == 401
assert len(c.get("/api/vendors", headers=H).json()) >= 25
d0 = c.get("/api/dashboard", headers=H).json()["kpis"]
bad = c.post("/api/vendors", headers=H, json={"business_name": "X", "contact_person": "Y", "email": "nope", "phone": "123", "category": "Retail", "pan": "a", "gst": "b", "executive_id": 3})
assert bad.status_code == 422
v = c.post("/api/vendors", headers=H, json={"business_name": "Test Co", "contact_person": "T", "email": "t@test.in", "phone": "9876543210", "category": "Retail", "pan": "TESTP0000X", "gst": "00TEST0000Z1Z5", "executive_id": 3})
assert v.status_code == 201; vid = v.json()["id"]; assert len(v.json()["documents"]) == 5
assert c.get("/api/dashboard", headers=H).json()["kpis"]["total_vendors"] == d0["total_vendors"] + 1
assert c.put(f"/api/vendors/{vid}/status", headers=H, json={"new_status": "Approved"}).status_code == 422  # docs unverified
for d in v.json()["documents"]:
    assert c.put(f"/api/documents/{d['id']}", headers=H, json={"status": "Rejected"}).status_code == 422
    assert c.put(f"/api/documents/{d['id']}", headers=H, json={"status": "Verified"}).status_code == 200
for s in ["Documents Pending", "Under Verification", "Agreement Pending", "Approved"]:
    assert c.put(f"/api/vendors/{vid}/status", headers=H, json={"new_status": s, "remarks": "ok"}).status_code == 200
t = c.get(f"/api/vendors/{vid}", headers=H).json()["timeline"]; assert len(t) == 5 and t[0]["new_status"] == "Approved" and t[0]["previous_status"] == "Agreement Pending"
assert c.get("/api/dashboard", headers=H).json()["kpis"]["approved"] == d0["approved"] + 1
f = c.post("/api/followups", headers=H, json={"vendor_id": vid, "followup_date": "2020-01-01", "type": "Call", "executive_id": 3}); assert f.status_code == 201 and f.json()["overdue"] == 1
fid = f.json()["id"]; assert c.put(f"/api/followups/{fid}", headers=H, json={"vendor_id": vid, "followup_date": "2020-01-01", "type": "Call", "executive_id": 3, "status": "Completed"}).json()["overdue"] == 0
assert c.get("/api/dashboard?category=Retail", headers=H).json()["kpis"]["total_vendors"] < c.get("/api/dashboard", headers=H).json()["kpis"]["total_vendors"]
assert c.get("/api/analytics", headers=H).json()["executive_performance"]
E = login("priya@vendorflow.test"); assert c.delete(f"/api/vendors/{vid}", headers=E).status_code == 403
assert c.delete(f"/api/vendors/{vid}", headers=H).status_code == 204 and c.get(f"/api/vendors/{vid}", headers=H).status_code == 404
print("ALL WORKFLOW TESTS PASSED")
