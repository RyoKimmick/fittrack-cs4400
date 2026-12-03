# FitTrack — Workout & Fitness Analytics App (CS 4400 Phase IV)

FitTrack is a full-stack database application built with **Python, Streamlit, Plotly, MySQL 8.x, and MongoDB**. It pairs a normalized relational database for structured exercise catalogs and weekly workout plans with a document NoSQL database for variable workout session logs and daily recovery check-ins.

---

## Tech Stack & Required Software
* **Python:** 3.10+ (tested in VSCode with `.venv`)
* **Python Packages** (see `requirements.txt`): `streamlit`, `mysql-connector-python`, `pymongo`, `plotly`, `pandas`, `python-dotenv`
* **SQL Database:** MySQL Community Server 8.x (required for `CHECK` constraint enforcement)
* **NoSQL Database:** MongoDB Community Server (running locally on port `27017`)

---

## Repository Guide (Where to Find Required Components)

| Required Component | File Path(s) | Description |
| :--- | :--- | :--- |
| **Frontend UI & Dynamic Visualizations** | `app.py` | 5-tab Streamlit interface with live DB-backed sidebar, Plan Builder CRUD, Exercise Library search, MongoDB logging forms, and 3 interactive Plotly charts |
| **Backend / Database Connections** | `backend/db_config.py` | Loads `.env` credentials and manages MySQL and MongoDB connections |
| **SQL Query & CRUD Layer** | `backend/sql_queries.py` | Parameterized 4–5 table joins, volume/ranking aggregations, library search, and Plan Builder `INSERT`/`UPDATE`/`DELETE` with constraint handling |
| **NoSQL Query & Write Layer** | `backend/nosql_queries.py` | Indexed `workout_logs` reads, `$match`/`$group` KPI aggregation, `recovery_checkins` queries, and flexible document inserts |
| **SQL Schema Script** | `db/sql/schema.sql` | Creates the `fittrack` database and 5 normalized tables (`users`, `muscle_groups`, `exercises`, `workout_plans`, `plan_exercises`) with PKs, FKs, `CHECK`, and `UNIQUE` constraints |
| **SQL Seed Data** | `db/sql/seed.sql` | Populates 5 users, 8 muscle groups, 20 exercises, 7 workout plans (5 active, 2 inactive), and 72 weekly schedule entries |
| **NoSQL Seed Script** | `db/nosql/seed_nosql.py` | Populates `fittrack_nosql` with ~210 nested `workout_logs` (90 days) and ~250 `recovery_checkins` (60 days) aligned with MySQL IDs |
| **NoSQL Index Script** | `db/nosql/create_indexes.py` | Benchmarks Access Pattern #1 before/after creating the compound index `{ user_id: 1, session_date: -1 }` on `workout_logs` |
| **NoSQL Index Proof (`.explain()`)** | `db/nosql/explain_output.txt` | Saved before/after MongoDB `.explain("executionStats")` output proving `SORT -> COLLSCAN` shifts to `FETCH -> IXSCAN` |
| **Environment Template** | `.env.example` | Template for local database credentials (real `.env` is excluded via `.gitignore`) |

---

## Step-by-Step Setup & Run Instructions

### 1. Clone the Repository & Install Python Dependencies
```powershell
git clone <your-repo-url>
cd fittrack-cs4400
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt