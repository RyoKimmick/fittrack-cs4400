from datetime import date, datetime, time, timedelta
import pymongo
from bson import ObjectId
from bson.errors import InvalidId

# Works whether imported from app.py ("from backend.nosql_queries import ...")
# or run directly ("python backend/nosql_queries.py")
try:
    from backend.db_config import get_mongo_db
except ImportError:
    from db_config import get_mongo_db


# ---------------------------------------------------------------------------
# 1. Internal Helpers (Date Normalization, Safe Volume Math, Serialization)
# ---------------------------------------------------------------------------

def _to_datetime(value, end_of_day=False):
    """
    Convert a Python date (such as from Streamlit's st.date_input) or datetime
    into a datetime object that PyMongo can serialize as a BSON Date.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        bound_time = time(23, 59, 59, 999999) if end_of_day else time(0, 0, 0)
        return datetime.combine(value, bound_time)
    raise TypeError(f"Expected date, datetime, or None; got {type(value).__name__}")


def _build_date_filter(start_date=None, end_date=None):
    """Build a MongoDB $gte / $lte date-range dictionary if bounds are provided."""
    date_filter = {}
    start_dt = _to_datetime(start_date, end_of_day=False)
    end_dt = _to_datetime(end_date, end_of_day=True)
    if start_dt is not None:
        date_filter["$gte"] = start_dt
    if end_dt is not None:
        date_filter["$lte"] = end_dt
    return date_filter


def calculate_session_volume(logged_exercises):
    """
    Safely compute total lifted volume (sum of weight_lbs * reps) and total sets
    across all nested exercises in a workout_logs document.
    Timed exercises (e.g., Plank) and bodyweight sets without weight_lbs default
    to 0 lbs instead of raising a KeyError.
    """
    total_volume = 0.0
    total_sets = 0

    for exercise in logged_exercises or []:
        sets = exercise.get("sets", [])
        total_sets += len(sets)
        for s in sets:
            weight = s.get("weight_lbs", s.get("added_weight_lbs", 0)) or 0
            reps = s.get("reps", 0) or 0
            total_volume += weight * reps

    return round(total_volume, 1), total_sets


# ---------------------------------------------------------------------------
# 2. Read Operations (Access Patterns #1 and #2 + Aggregation Helper)
# ---------------------------------------------------------------------------

def get_user_workout_logs(user_id, start_date=None, end_date=None, limit=None):
    """
    Access Pattern #1 (Indexed via { user_id: 1, session_date: -1 }):
    Fetch a user's completed workout sessions sorted newest-first, optionally
    bounded by start_date and end_date. Adds computed 'total_volume_lbs' and
    'total_sets' fields for Streamlit charts and session cards.
    """
    db = get_mongo_db()
    query = {"user_id": int(user_id)}

    date_filter = _build_date_filter(start_date, end_date)
    if date_filter:
        query["session_date"] = date_filter

    cursor = db["workout_logs"].find(query).sort("session_date", pymongo.DESCENDING)
    if limit is not None:
        cursor = cursor.limit(int(limit))

    logs = []
    for doc in cursor:
        doc["_id"] = str(doc["_id"])
        volume, total_sets = calculate_session_volume(doc.get("logged_exercises"))
        doc["total_volume_lbs"] = volume
        doc["total_sets"] = total_sets
        doc["exercise_count"] = len(doc.get("logged_exercises", []))
        logs.append(doc)

    return logs


def get_user_recovery_checkins(user_id, start_date=None, end_date=None, sore_muscle=None):
    """
    Access Pattern #2:
    Fetch a user's daily recovery & equipment check-ins sorted newest-first,
    with optional date range and sore-muscle array filtering.
    """
    db = get_mongo_db()
    query = {"user_id": int(user_id)}

    date_filter = _build_date_filter(start_date, end_date)
    if date_filter:
        query["checkin_date"] = date_filter

    if sore_muscle and sore_muscle != "All":
        # MongoDB automatically matches when the string appears inside the sore_muscles array
        query["sore_muscles"] = sore_muscle

    cursor = db["recovery_checkins"].find(query).sort("checkin_date", pymongo.DESCENDING)

    checkins = []
    for doc in cursor:
        doc["_id"] = str(doc["_id"])
        checkins.append(doc)

    return checkins


def get_workout_summary_stats(user_id, start_date=None, end_date=None):
    """
    Aggregation Helper (uses { user_id: 1, session_date: -1 } in $match):
    Compute total sessions, average duration, and average RPE for dashboard KPI cards.
    """
    db = get_mongo_db()
    match_stage = {"user_id": int(user_id)}

    date_filter = _build_date_filter(start_date, end_date)
    if date_filter:
        match_stage["session_date"] = date_filter

    pipeline = [
        {"$match": match_stage},
        {
            "$group": {
                "_id": "$user_id",
                "total_sessions": {"$sum": 1},
                "avg_duration_minutes": {"$avg": "$duration_minutes"},
                "avg_overall_rpe": {"$avg": "$overall_rpe"},
            }
        },
    ]

    result = list(db["workout_logs"].aggregate(pipeline))
    if not result:
        return {
            "total_sessions": 0,
            "avg_duration_minutes": 0.0,
            "avg_overall_rpe": 0.0,
        }

    stats = result[0]
    return {
        "total_sessions": stats["total_sessions"],
        "avg_duration_minutes": round(stats["avg_duration_minutes"] or 0.0, 1),
        "avg_overall_rpe": round(stats["avg_overall_rpe"] or 0.0, 1),
    }


# ---------------------------------------------------------------------------
# 3. Write Operations (Log Workout Session & Log Recovery Check-In)
# ---------------------------------------------------------------------------

def log_workout_session(
    user_id,
    plan_id,
    plan_name,
    duration_minutes,
    overall_rpe,
    logged_exercises,
    session_date=None,
    notes=None,
    cardio_finisher=None,
):
    """
    NoSQL Write #1:
    Insert a new completed workout session into workout_logs.
    Returns (success: bool, message: str, inserted_id: str | None).
    """
    if not logged_exercises:
        return False, "Please log at least one exercise before saving the workout.", None

    doc = {
        "user_id": int(user_id),
        "plan_id": int(plan_id) if plan_id is not None else None,
        "plan_name": plan_name,
        "session_date": _to_datetime(session_date) if session_date else datetime.now(),
        "duration_minutes": int(duration_minutes),
        "overall_rpe": round(float(overall_rpe), 1),
        "logged_exercises": logged_exercises,
    }

    # Omit optional fields when empty to preserve clean, flexible documents
    if notes and notes.strip():
        doc["notes"] = notes.strip()
    if cardio_finisher:
        doc["cardio_finisher"] = cardio_finisher

    try:
        db = get_mongo_db()
        res = db["workout_logs"].insert_one(doc)
        return True, "Workout session logged successfully.", str(res.inserted_id)
    except Exception as err:
        return False, f"Failed to log workout session: {err}", None


def log_recovery_checkin(
    user_id,
    readiness_score,
    sleep_hours,
    energy_level,
    sore_muscles=None,
    gym_location="Commercial Gym",
    available_equipment=None,
    checkin_date=None,
    tags=None,
    notes=None,
):
    """
    NoSQL Write #2:
    Insert a new daily recovery & equipment check-in into recovery_checkins.
    Returns (success: bool, message: str, inserted_id: str | None).
    """
    doc = {
        "user_id": int(user_id),
        "checkin_date": _to_datetime(checkin_date) if checkin_date else datetime.now(),
        "readiness_score": int(readiness_score),
        "sleep_hours": round(float(sleep_hours), 1),
        "energy_level": energy_level,
        "sore_muscles": list(sore_muscles) if sore_muscles else [],
        "gym_location": gym_location,
        "available_equipment": list(available_equipment) if available_equipment else [],
    }

    # Omit optional semi-structured fields when not provided
    if tags:
        doc["tags"] = list(tags)
    if notes and notes.strip():
        doc["notes"] = notes.strip()

    try:
        db = get_mongo_db()
        res = db["recovery_checkins"].insert_one(doc)
        return True, "Recovery check-in saved successfully.", str(res.inserted_id)
    except Exception as err:
        return False, f"Failed to save recovery check-in: {err}", None


def delete_workout_log(log_id):
    """Delete a workout_logs document by its string ObjectId."""
    try:
        oid = ObjectId(log_id)
    except InvalidId:
        return False, "Invalid workout log ID."

    try:
        db = get_mongo_db()
        res = db["workout_logs"].delete_one({"_id": oid})
        if res.deleted_count == 0:
            return False, "No matching workout log found."
        return True, "Workout log deleted."
    except Exception as err:
        return False, f"Failed to delete workout log: {err}"


def delete_recovery_checkin(checkin_id):
    """Delete a recovery_checkins document by its string ObjectId."""
    try:
        oid = ObjectId(checkin_id)
    except InvalidId:
        return False, "Invalid recovery check-in ID."

    try:
        db = get_mongo_db()
        res = db["recovery_checkins"].delete_one({"_id": oid})
        if res.deleted_count == 0:
            return False, "No matching recovery check-in found."
        return True, "Recovery check-in deleted."
    except Exception as err:
        return False, f"Failed to delete recovery check-in: {err}"


# ---------------------------------------------------------------------------
# 4. Built-In Verification Test (Run directly to verify all MongoDB functions)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    end_dt = date.today()
    start_dt = end_dt - timedelta(days=30)

    print("=== 1. Indexed Workout Logs (Alex, Last 30 Days) ===")
    recent_logs = get_user_workout_logs(user_id=1, start_date=start_dt, end_date=end_dt)
    print(f"  Found {len(recent_logs)} sessions.")
    for log in recent_logs[:3]:
        print(
            f"  {log['session_date'].strftime('%Y-%m-%d %H:%M')} | "
            f"{log['plan_name']} | {log['exercise_count']} exercises | "
            f"{log['total_sets']} sets | {log['total_volume_lbs']:,.0f} lbs | RPE {log['overall_rpe']}"
        )

    print("\n=== 2. Workout Summary Stats Aggregation (Alex, Last 30 Days) ===")
    stats = get_workout_summary_stats(user_id=1, start_date=start_dt, end_date=end_dt)
    print(f"  {stats}")

    print("\n=== 3. Recovery Check-Ins (Alex, Last 30 Days, Sore='Quads') ===")
    quad_checkins = get_user_recovery_checkins(
        user_id=1, start_date=start_dt, end_date=end_dt, sore_muscle="Quads"
    )
    print(f"  Found {len(quad_checkins)} check-ins with sore Quads.")
    for c in quad_checkins[:3]:
        print(
            f"  {c['checkin_date'].strftime('%Y-%m-%d')} | "
            f"Readiness: {c['readiness_score']}/10 | Sleep: {c['sleep_hours']}h | "
            f"Sore: {c['sore_muscles']}"
        )

    print("\n=== 4. Write + Cleanup Smoke Test (Workout Log & Recovery Check-In) ===")
    sample_exercises = [
        {
            "exercise_id": 1,
            "exercise_name": "Barbell Bench Press",
            "muscle_group": "Chest",
            "sets": [
                {"set_num": 1, "weight_lbs": 155, "reps": 8, "rpe": 7.5},
                {"set_num": 2, "weight_lbs": 165, "reps": 6, "rpe": 8.5},
            ],
        },
        {
            "exercise_id": 18,
            "exercise_name": "Plank",
            "muscle_group": "Core",
            "sets": [{"set_num": 1, "duration_seconds": 60}],
        },
    ]
    ok_w, msg_w, new_log_id = log_workout_session(
        user_id=1,
        plan_id=1,
        plan_name="Push / Pull / Legs",
        duration_minutes=55,
        overall_rpe=8.0,
        logged_exercises=sample_exercises,
        notes="Smoke test session",
    )
    print(f"  LOG WORKOUT:    {ok_w} | {msg_w} (id={new_log_id})")

    ok_r, msg_r, new_chk_id = log_recovery_checkin(
        user_id=1,
        readiness_score=8,
        sleep_hours=7.5,
        energy_level="high",
        sore_muscles=["Chest"],
        available_equipment=["Barbell", "Dumbbells"],
        tags=["smoke-test"],
    )
    print(f"  LOG CHECK-IN:   {ok_r} | {msg_r} (id={new_chk_id})")

    # Clean up smoke-test documents so seeded data stays untouched
    if new_log_id:
        ok_dw, msg_dw = delete_workout_log(new_log_id)
        print(f"  DELETE WORKOUT: {ok_dw} | {msg_dw}")
    if new_chk_id:
        ok_dr, msg_dr = delete_recovery_checkin(new_chk_id)
        print(f"  DELETE CHECKIN: {ok_dr} | {msg_dr}")