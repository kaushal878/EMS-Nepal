# Biratnagar Offline Inventory System

Lightweight offline-first inventory web app for small shops in Biratnagar, Nepal.

## Stack
- Frontend: HTML + TailwindCSS CDN + FontAwesome CDN
- Backend: Python Flask
- Database: SQLite (`database.sqlite`)

## Features
- Dashboard: total products, stock value, today's sales, low stock alerts
- Product management: add, delete, list with search/filter
- Stock management: stock in (purchase), stock out (manual reduction)
- Sales entry with automatic stock deduction
- Daily report with estimated profit and low stock list
- Seed data with 5 products

## Folder Structure
- `frontend/` : UI page
- `backend/` : Flask API
- `database.sqlite` : local file DB (created automatically)

## 5-Minute Local Setup
1. Install Python 3.10+
2. Open terminal in project folder
3. Run:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r backend/requirements.txt
   python backend/app.py
   ```
4. Open browser: `http://localhost:5000`

## API Endpoints
- `GET /api/dashboard`
- `GET /api/products?search=&category=`
- `POST /api/products`
- `PUT /api/products/:id`
- `DELETE /api/products/:id`
- `POST /api/stock/add`
- `POST /api/stock/reduce`
- `POST /api/sales`
- `GET /api/sales/today`
- `GET /api/reports/daily?date=YYYY-MM-DD`

## Notes
- Works offline after dependencies are installed.
- Currency default is NPR (Rs.).
- Optional login/export not included to keep app very lightweight.
