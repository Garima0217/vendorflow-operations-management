# VendorFlow – Vendor Onboarding & Operations Management System

A full-stack portfolio project for vendor onboarding, document verification, follow-ups and operations analytics.
**Stack:** React + TypeScript + Tailwind CSS + Recharts · FastAPI · SQLite · JWT auth with roles.
All data is fictional test data (dummy PAN/GST values are prefixed `TEST`).

## Features
- **Login/logout** with roles: admin, manager, executive (executives cannot add/edit/delete vendors or reopen closed ones)
- **Dashboard:** 6 KPI cards and 5 charts, filtered by date, category and status – all computed from the database
- **Vendors:** add, edit, view, delete (with confirmation), search, status/category filters, sort by registration date, form validation
- **Document Verification:** 5 documents per vendor, 5 statuses, rejection remarks required
- **Onboarding Tracker:** stage board, status updates with remarks; Approved requires all documents Verified; Rejected requires remarks
- **Vendor timeline:** previous status, new status, updated by, timestamp, remarks
- **Follow-ups:** create, edit, delete, complete; pending/completed/overdue views and overdue alerts
- **Performance Analytics:** average onboarding time, verification rate, approval rate, executive allocation and performance report, monthly performance
- **Settings:** account, role permissions, workflow reference
- Loading, success (toast) and error states throughout

## Run locally (Windows)
Requires Python 3.10+ and Node.js 18+.

**Backend** (terminal 1)
```
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python seed.py
uvicorn app:app --reload
```
**Frontend** (terminal 2)
```
cd frontend
npm install
npm run dev
```
Open http://localhost:5173. API docs: http://localhost:8000/docs.
Optionally copy `.env.example` to `.env` and set `SECRET_KEY` before deploying anywhere beyond your laptop.

**Demo logins** (password `Password@123`): `admin@vendorflow.test`, `manager@vendorflow.test`, `priya@vendorflow.test` (executive).

## Testing
- Backend workflow test: `cd backend && python test_workflows.py` (login, validation, add vendor, documents, status flow, timeline, follow-ups, filters, analytics, permissions)
- Frontend type-check and build: `cd frontend && npm run build`
- Manual checklist: add a vendor → verify its 5 documents → move it through each stage to Approved → create a follow-up with a past date (overdue alert appears) → check Dashboard and Analytics numbers changed.

## Screenshots
Add your own after running the app (not included): save images in `docs/screenshots/` and link them here.

## Project structure
```
backend/   app.py (API, schema, seed), seed.py, test_workflows.py, requirements.txt
frontend/  src/ (App, pages, ui, api), package.json, Tailwind/Vite config
.env.example  .gitignore  README.md
```
