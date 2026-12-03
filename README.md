# FitTrack — Workout & Fitness Analytics

**CS 4400 — Phase IV Database Application Project (Fall 2026)**

FitTrack is a full-stack, polyglot-persistence fitness tracking and analytics application built with **Python**, **Streamlit**, **Plotly**, **MySQL 8.x**, and **MongoDB**. It separates structured, normalized workout catalogs and weekly schedules (MySQL) from flexible, nested workout session logs and daily recovery check-ins (MongoDB), surfacing live database-driven insights across five interactive tabs.

---

## Grader Component Map (Where to Find Everything)

| Rubric Component | File Path(s) | Description |
| :--- | :--- | :--- |
| **Frontend / User Interface** | `app.py` | 5-tab Streamlit web app with live sidebar filters, CRUD forms, MongoDB logging forms, and 3 interactive Plotly visualizations. |
| **Backend / Database Connections** | `backend/db_config.py` | Centralized MySQL (`mysql-connector-python`) and MongoDB (`pymongo`) connection helpers reading from `.env`. |
| **Backend / SQL Logic & CRUD** | `backend/sql_queries.py` | Parameterized MySQL queries: 5-table schedule join, 4-table volume aggregation, active-plan exercise leaderboard, multi-filter search, and Plan Builder `INSERT`/`UPDATE`/`DELETE` with constraint handling. |
| **Backend / NoSQL Logic** | `backend/nosql_queries.py` | MongoDB read/write helpers, date/volume utilities, indexed workout history queries, recovery check-in filters, and a `$match`/`$group` summary aggregation pipeline. |
| **SQL Schema Script** | `db/sql/schema.sql` | Creates the `fittrack` database and 5 normalized tables (`users`, `muscle_groups`, `exercises`, `workout_plans`, `plan_exercises`) with PKs, FKs (`CASCADE`/`RESTRICT`), `CHECK`, and `UNIQUE` constraints. |
| **SQL Seed Data** | `db/sql/seed.sql` | Populates 5 users, 8 muscle groups, 20 exercises, 7 workout plans (5 active, 2 inactive), and 72 weekly schedule entries. |
| **NoSQL Seed Script** | `db/nosql/seed_nosql.py` | Populates `fittrack_nosql` with ~210 nested `workout_logs` (90 days, variable set schemas & optional cardio finishers) and ~250 `recovery_checkins` (60 days), aligned with MySQL IDs (`user_id` 1–5, `exercise_id` 1–20). |
| **NoSQL Index Script** | `db/nosql/create_indexes.py` | Creates the compound secondary index `{ user_id: 1, session_date: -1 }` (`idx_user_session_date`) on `workout_logs` and captures before/after `.explain("executionStats")` plans. |
| **NoSQL Index Diagnostics Proof** | `db/nosql/explain_output.txt` | Saved before/after query plan comparison proving `SORT -> COLLSCAN` improves to `FETCH -> IXSCAN` with zero in-memory sort and sharply reduced `totalDocsExamined`. |
| **Dependencies & Config Template** | `requirements.txt`, `.env.example` | Python package requirements and environment variable template for local database credentials. |

---

## Repository Structure

```text
fittrack-cs4400/
├── app.py                      # Main Streamlit UI (frontend)
├── requirements.txt            # Python package dependencies
├── README.md                   # Setup instructions & grader guide
├── .env.example                # Environment variable template (safe to commit)
├── .gitignore                  # Excludes .env, .venv/, and Python caches
├── backend/
│   ├── db_config.py            # MySQL & MongoDB connection helpers
│   ├── sql_queries.py          # Parameterized SQL queries, aggregations & CRUD
│   └── nosql_queries.py        # MongoDB reads, writes & aggregation pipeline
└── db/
    ├── sql/
    │   ├── schema.sql          # 5-table MySQL schema & constraints
    │   └── seed.sql            # Sample MySQL seed data
    └── nosql/
        ├── seed_nosql.py       # MongoDB seed generator (2 collections)
        ├── create_indexes.py   # Secondary compound index + .explain() benchmark
        └── explain_output.txt  # Saved COLLSCAN -> IXSCAN diagnostic output
```

---

## Required Software & Dependencies

### System Software
* **Python 3.9+** (tested with Python 3.x)
* **MySQL Community Server 8.0.16+** (required for enforced `CHECK` constraints)
* **MongoDB Community Server** (running locally on default port `27017`)

### Python Packages (`requirements.txt`)
* `streamlit` — Interactive web UI framework
* `mysql-connector-python` — MySQL database driver
* `pymongo` — MongoDB database driver
* `plotly` — Interactive charts and time-series visualizations
* `pandas` — Data framing for tables and Plotly inputs
* `python-dotenv` — Loads local credentials from `.env`

---

## Step-by-Step Setup & Run Instructions

### 1. Clone the Repository & Install Python Dependencies

```bash
git clone <https://github.com/RyoKimmick/fittrack-cs4400>
cd fittrack-cs4400
```

Create and activate a virtual environment, then install dependencies:

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Local Database Credentials (`.env`)

Copy `.env.example` to a new file named `.env` in the project root and update `MYSQL_PASSWORD` with your local MySQL root password:

```text
MYSQL_HOST=localhost
MYSQL_USER=root
MYSQL_PASSWORD=your_mysql_password_here
MYSQL_DATABASE=fittrack

MONGO_URI=mongodb://localhost:27017/
MONGO_DB=fittrack_nosql
```

Confirm both MySQL and MongoDB services are running and reachable:

```bash
python backend/db_config.py
```

*Expected output:* `MySQL connected successfully!` and `MongoDB connected successfully!`

### 3. Initialize & Seed the MySQL Database

Run `schema.sql` to create the `fittrack` database and all 5 tables, then run `seed.sql` to load sample data:

**Windows (PowerShell):**
```powershell
Get-Content db/sql/schema.sql | mysql -u root -p
Get-Content db/sql/seed.sql | mysql -u root -p
```

**macOS / Linux:**
```bash
mysql -u root -p < db/sql/schema.sql
mysql -u root -p < db/sql/seed.sql
```

*(Optional)* Verify all SQL joins, aggregations, searches, and CRUD round-trips with the built-in smoke test:

```bash
python backend/sql_queries.py
```

### 4. Seed MongoDB & Create the Secondary Index

Populate `workout_logs` (~210 documents) and `recovery_checkins` (~250 documents):

```bash
python db/nosql/seed_nosql.py
```

Create the compound secondary index `{ user_id: 1, session_date: -1 }` on `workout_logs` and regenerate the before/after `.explain("executionStats")` proof in `db/nosql/explain_output.txt`:

```bash
python db/nosql/create_indexes.py
```

*(Optional)* Run the MongoDB backend smoke test:

```bash
python backend/nosql_queries.py
```

### 5. Launch the Application

```bash
streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) in your browser.

---

## Database Highlights

* **MySQL (`fittrack`):** 5 normalized tables (`users`, `muscle_groups`, `exercises`, `workout_plans`, `plan_exercises`) enforcing `PRIMARY KEY`, `FOREIGN KEY` (`ON DELETE CASCADE` / `ON DELETE RESTRICT`), `CHECK (target_sets > 0)`, `CHECK (target_reps > 0)`, `UNIQUE (user_id, plan_name)`, and `UNIQUE (plan_id, exercise_id, day_of_week)`.
* **MongoDB (`fittrack_nosql`):** 2 collections:
  * `workout_logs` — Embedded `logged_exercises` and variable set schemas (weighted lifts with `weight_lbs`/`reps`/`rpe`, bodyweight sets with optional `added_weight_lbs`, timed holds with `duration_seconds`), plus optional `notes` and `cardio_finisher` subdocuments.
  * `recovery_checkins` — Semi-structured daily `readiness_score`, `sleep_hours`, `energy_level`, variable-length `sore_muscles` and `available_equipment` arrays, and optional `tags`/`notes`.
* **Secondary Index (`idx_user_session_date`):** Compound index `{ user_id: 1, session_date: -1 }` on `workout_logs` following the Equality-Sort-Range (ESR) pattern to support newest-first, date-filtered workout history queries without a collection scan (`COLLSCAN`) or in-memory sort (`SORT`).

---

## Application Features & Dynamic Outputs

1. **My Workout Plan (Tab 1):** Live 5-table MySQL join (`users` → `workout_plans` → `plan_exercises` → `exercises` → `muscle_groups`) driven by the sidebar user, plan, and day-of-week selectors.
2. **Plan Builder (Tab 2):** Full MySQL CRUD (`INSERT`, `UPDATE`, `DELETE`) on `plan_exercises` with graceful UI handling for `UNIQUE` and `CHECK` constraint violations. Changes immediately persist and recalculate Tab 1 and Tab 5.
3. **Exercise Library (Tab 3):** Parameterized `LIKE` keyword search and multi-dropdown filtering by muscle group, equipment, and difficulty across `exercises` and `muscle_groups`.
4. **Log Workout & Check-In (Tab 4):** Flexible MongoDB write workflows supporting weighted, bodyweight, and timed-hold sets, optional cardio finishers, and daily recovery/equipment check-ins linked to the active MySQL user.
5. **Analytics & Visualizations (Tab 5):** Three live, database-backed Plotly outputs:
   * **Muscle Group Volume & Balance Dashboard (MySQL, 4 tables):** Interactive bar chart colored by `body_region` with a Sets vs. Reps toggle and body-region filter.
   * **Most-Programmed Exercises Leaderboard (MySQL, 4 tables):** Ranked horizontal bar chart and sortable table aggregating `COUNT(DISTINCT plan_id)` and `AVG(target_sets)` across active plans, with muscle-group, equipment, difficulty, and Top-N slider controls.
   * **Workout Performance & Recovery Timeline (MongoDB, 2 collections):** KPI summary cards, two stacked time-series charts (Session Lifted Volume from `workout_logs` via the compound index + Daily Readiness & Sleep from `recovery_checkins`), and expandable session logs displaying variable per-exercise schemas.