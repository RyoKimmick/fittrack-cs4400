# FitTrack — Workout & Fitness Analytics App (CS 4400 Phase IV)

FitTrack is a full-stack database application built with **Python, Streamlit, MySQL 8.x, and MongoDB**. It pairs a normalized relational database for structured exercise catalogs and weekly workout plans with a document NoSQL database for variable workout session logs and daily recovery check-ins.

## Tech Stack
- **Frontend & App Framework:** Python 3.x, Streamlit, Plotly, Pandas
- **SQL Database:** MySQL 8.x (`mysql-connector-python`)
- **NoSQL Database:** MongoDB (`pymongo`)

## Repository Guide (Where to Find Required Components)
- **Frontend UI & Visualizations:** `app.py`
- **Backend / Database Logic:** `backend/db_config.py`, `backend/sql_queries.py`, `backend/nosql_queries.py`
- **SQL Schema & Seed Data:** `db/sql/schema.sql`, `db/sql/seed.sql`
- **NoSQL Seed Data & Indexing:** `db/nosql/seed_nosql.py`, `db/nosql/create_indexes.py`
- **NoSQL Index Diagnostics (Before/After `.explain()`):** `db/nosql/explain_output.txt`

## Setup & Run Instructions
*(To be finalized during Phases 2 & 3)*
1. Install Python dependencies: `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and add your local MySQL/MongoDB credentials.
3. Run `db/sql/schema.sql` and `db/sql/seed.sql` in MySQL.
4. Run `python db/nosql/seed_nosql.py` and `python db/nosql/create_indexes.py`.
5. Launch the app: `streamlit run app.py`