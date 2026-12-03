import os
import sys
import json
from datetime import datetime, timedelta
import pymongo

# Ensure the project root is on sys.path when running this script directly
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

from backend.db_config import get_mongo_db

OUTPUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "explain_output.txt")


def extract_stages(plan_node):
    """
    Recursively walk a MongoDB execution/planner tree from outer stage to inner stage
    and return a list of stage names (e.g., ['SORT', 'COLLSCAN'] or ['FETCH', 'IXSCAN']).
    """
    if not isinstance(plan_node, dict):
        return []

    stages = []
    if "stage" in plan_node:
        stages.append(plan_node["stage"])

    if "inputStage" in plan_node:
        stages.extend(extract_stages(plan_node["inputStage"]))
    elif "inputStages" in plan_node:
        for child in plan_node["inputStages"]:
            stages.extend(extract_stages(child))

    return stages


def find_index_name(plan_node):
    """Recursively locate the indexName used by an IXSCAN stage, if any."""
    if not isinstance(plan_node, dict):
        return None
    if plan_node.get("stage") == "IXSCAN":
        return plan_node.get("indexName")
    if "inputStage" in plan_node:
        return find_index_name(plan_node["inputStage"])
    for child in plan_node.get("inputStages", []):
        found = find_index_name(child)
        if found:
            return found
    return None


def summarize_explain(explain_doc):
    """Pull the key diagnostic metrics out of a MongoDB explain() document."""
    exec_stats = explain_doc.get("executionStats", {})
    exec_stages = exec_stats.get("executionStages", {})
    winning_plan = explain_doc.get("queryPlanner", {}).get("winningPlan", {})

    stages = extract_stages(exec_stages) or extract_stages(winning_plan)
    index_used = find_index_name(exec_stages) or find_index_name(winning_plan) or "NONE (Collection Scan)"

    return {
        "stages": " -> ".join(stages),
        "index_used": index_used,
        "in_memory_sort": "SORT" in stages,
        "nReturned": exec_stats.get("nReturned"),
        "totalDocsExamined": exec_stats.get("totalDocsExamined"),
        "totalKeysExamined": exec_stats.get("totalKeysExamined"),
        "executionTimeMillis": exec_stats.get("executionTimeMillis"),
    }


def run_index_benchmark():
    db = get_mongo_db()
    workout_col = db["workout_logs"]

    total_docs = workout_col.count_documents({})
    if total_docs == 0:
        print("ERROR: 'workout_logs' is empty. Run 'python db/nosql/seed_nosql.py' first.")
        return

    # Real Access Pattern #1 query:
    # Fetch Alex's (user_id=1) completed workouts over the last 30 days, newest first
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)
    query_filter = {
        "user_id": 1,
        "session_date": {"$gte": start_date, "$lte": end_date},
    }
    sort_spec = [("session_date", pymongo.DESCENDING)]

    # ------------------------------------------------------------------
    # 1. BEFORE: Drop all non-default secondary indexes (_id_ always stays)
    # ------------------------------------------------------------------
    workout_col.drop_indexes()
    before_explain = workout_col.find(query_filter).sort(sort_spec).explain()
    before_summary = summarize_explain(before_explain)

    # ------------------------------------------------------------------
    # 2. CREATE COMPOUND INDEX: { user_id: 1, session_date: -1 }
    # ------------------------------------------------------------------
    index_name = workout_col.create_index(
        [("user_id", pymongo.ASCENDING), ("session_date", pymongo.DESCENDING)],
        name="idx_user_session_date",
    )

    # ------------------------------------------------------------------
    # 3. AFTER: Run the exact same query with the new compound index
    # ------------------------------------------------------------------
    after_explain = workout_col.find(query_filter).sort(sort_spec).explain()
    after_summary = summarize_explain(after_explain)

    # List active indexes on workout_logs to confirm creation
    active_indexes = list(workout_col.list_indexes())

    # ------------------------------------------------------------------
    # 4. Build readable report and write to db/nosql/explain_output.txt
    # ------------------------------------------------------------------
    lines = [
        "=" * 76,
        "FitTrack MongoDB Secondary Index Diagnostic Report",
        "=" * 76,
        f"Generated At:        {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Database:            {db.name}",
        f"Collection:          workout_logs ({total_docs} total documents)",
        "Index Created:       { user_id: 1, session_date: -1 } (name: " + index_name + ")",
        "Access Pattern #1:   Fetch user_id=1 workouts in the last 30 days, sorted newest-first",
        f"Filter Window:       {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}",
        "",
        "-" * 76,
        "BEFORE vs. AFTER COMPARISON SUMMARY",
        "-" * 76,
        f"{'Metric':<25} | {'BEFORE (No Index)':<22} | {'AFTER (Indexed)':<22}",
        "-" * 76,
        f"{'Execution Stages':<25} | {before_summary['stages']:<22} | {after_summary['stages']:<22}",
        f"{'Index Used':<25} | {before_summary['index_used']:<22} | {after_summary['index_used']:<22}",
        f"{'In-Memory SORT Stage':<25} | {str(before_summary['in_memory_sort']):<22} | {str(after_summary['in_memory_sort']):<22}",
        f"{'nReturned':<25} | {str(before_summary['nReturned']):<22} | {str(after_summary['nReturned']):<22}",
        f"{'totalDocsExamined':<25} | {str(before_summary['totalDocsExamined']):<22} | {str(after_summary['totalDocsExamined']):<22}",
        f"{'totalKeysExamined':<25} | {str(before_summary['totalKeysExamined']):<22} | {str(after_summary['totalKeysExamined']):<22}",
        f"{'executionTimeMillis':<25} | {str(before_summary['executionTimeMillis']):<22} | {str(after_summary['executionTimeMillis']):<22}",
        "-" * 76,
        "",
        "ACTIVE INDEXES ON workout_logs:",
        json.dumps(active_indexes, indent=2, default=str),
        "",
        "=" * 76,
        "RAW EXPLAIN OUTPUT — BEFORE INDEX (COLLSCAN + SORT)",
        "=" * 76,
        json.dumps(
            {
                "queryPlanner": before_explain.get("queryPlanner"),
                "executionStats": before_explain.get("executionStats"),
            },
            indent=2,
            default=str,
        ),
        "",
        "=" * 76,
        "RAW EXPLAIN OUTPUT — AFTER INDEX (IXSCAN, NO IN-MEMORY SORT)",
        "=" * 76,
        json.dumps(
            {
                "queryPlanner": after_explain.get("queryPlanner"),
                "executionStats": after_explain.get("executionStats"),
            },
            indent=2,
            default=str,
        ),
        "",
    ]

    report_text = "\n".join(lines)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(report_text)

    # Print the concise summary portion to the terminal
    summary_end_idx = lines.index("ACTIVE INDEXES ON workout_logs:")
    print("\n".join(lines[:summary_end_idx]))
    print(f"Full diagnostic proof saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    run_index_benchmark()