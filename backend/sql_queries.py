import os
import sys
from mysql.connector import Error, IntegrityError

# Allow running this file directly (python backend/sql_queries.py) OR importing it from app.py
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.db_config import get_mysql_connection


# =============================================================================
# INTERNAL EXECUTION HELPERS
# =============================================================================

def _execute_select(query, params=None):
    """Run a parameterized SELECT query and return results as a list of dicts."""
    conn = get_mysql_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(query, params or ())
        return cursor.fetchall()
    finally:
        cursor.close()
        conn.close()


# =============================================================================
# 1. DROPDOWN / UI HELPER QUERIES
# =============================================================================

def get_all_users():
    """Fetch all users for the Streamlit sidebar profile selector."""
    query = """
        SELECT user_id, username, email, fitness_goal
        FROM users
        ORDER BY username ASC;
    """
    return _execute_select(query)


def get_plans_by_user(user_id):
    """Fetch all workout plans belonging to a specific user (active plans first)."""
    query = """
        SELECT plan_id, plan_name, is_active, created_at
        FROM workout_plans
        WHERE user_id = %s
        ORDER BY is_active DESC, created_at DESC;
    """
    return _execute_select(query, (user_id,))


def get_user_plans(user_id):
    """Fetch all workout plans belonging to a specific user."""
    return get_plans_by_user(user_id)


def get_all_exercises():
    """Fetch exercises with the fields used by the plan builder and workout logger."""
    query = """
        SELECT
            e.exercise_id,
            e.name,
            mg.name AS muscle_group,
            e.equipment,
            e.difficulty
        FROM exercises e
        INNER JOIN muscle_groups mg ON e.muscle_group_id = mg.muscle_group_id
        ORDER BY e.name ASC;
    """
    return _execute_select(query)


def get_all_muscle_groups():
    """Fetch all muscle groups for filter dropdowns."""
    query = """
        SELECT muscle_group_id, name, body_region
        FROM muscle_groups
        ORDER BY name ASC;
    """
    return _execute_select(query)


def get_all_equipment_types():
    """Fetch distinct equipment types dynamically from the exercises catalog."""
    query = """
        SELECT DISTINCT equipment
        FROM exercises
        ORDER BY equipment ASC;
    """
    rows = _execute_select(query)
    return [row["equipment"] for row in rows]


def get_filter_options():
    """Fetch distinct exercise catalog values used by the app's filters."""
    muscle_group_rows = get_all_muscle_groups()
    muscle_groups = [row["name"] for row in muscle_group_rows]
    body_regions = sorted({row["body_region"] for row in muscle_group_rows})
    equipment = get_all_equipment_types()
    difficulty_rows = _execute_select(
        "SELECT DISTINCT difficulty FROM exercises ORDER BY difficulty ASC;"
    )
    return {
        "muscle_groups": muscle_groups,
        "body_regions": body_regions,
        "equipment": equipment,
        "difficulties": [row["difficulty"] for row in difficulty_rows],
    }


# =============================================================================
# 2. WEEKLY WORKOUT SCHEDULE (5-TABLE JOIN #1 + USER-CONTROLLED QUERY #2)
# =============================================================================

def get_weekly_schedule(user_id, plan_id, day_of_week=None):
    """
    Pull a user's scheduled exercises for a given plan, optionally filtered by day.
    Joins 5 tables: users -> workout_plans -> plan_exercises -> exercises -> muscle_groups.
    """
    query = """
        SELECT
            pe.plan_exercise_id,
            u.username,
            wp.plan_name,
            pe.day_of_week,
            e.exercise_id,
            e.name AS exercise_name,
            mg.name AS muscle_group,
            mg.body_region,
            e.equipment,
            e.difficulty,
            pe.target_sets,
            pe.target_reps,
            (pe.target_sets * pe.target_reps) AS total_target_reps
        FROM users u
        INNER JOIN workout_plans wp ON u.user_id = wp.user_id
        INNER JOIN plan_exercises pe ON wp.plan_id = pe.plan_id
        INNER JOIN exercises e ON pe.exercise_id = e.exercise_id
        INNER JOIN muscle_groups mg ON e.muscle_group_id = mg.muscle_group_id
        WHERE u.user_id = %s
          AND wp.plan_id = %s
    """
    params = [user_id, plan_id]

    if day_of_week and day_of_week != "All Days":
        query += " AND pe.day_of_week = %s"
        params.append(day_of_week)

    query += """
        ORDER BY
            FIELD(pe.day_of_week, 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'),
            pe.plan_exercise_id ASC;
    """
    return _execute_select(query, tuple(params))


# =============================================================================
# 3. MUSCLE GROUP VOLUME BREAKDOWN (4-TABLE JOIN #2 + DERIVED RESULT #1)
# =============================================================================

def get_muscle_group_volume(plan_id, day_of_week=None, body_region=None):
    """
    Calculate total scheduled exercises, target sets, and target reps per muscle group.
    Joins 4 tables: workout_plans -> plan_exercises -> exercises -> muscle_groups.
    """
    query = """
        SELECT
            mg.name AS muscle_group,
            mg.body_region,
            COUNT(pe.plan_exercise_id) AS scheduled_exercises,
            SUM(pe.target_sets) AS total_target_sets,
            SUM(pe.target_sets * pe.target_reps) AS total_target_reps
        FROM workout_plans wp
        INNER JOIN plan_exercises pe ON wp.plan_id = pe.plan_id
        INNER JOIN exercises e ON pe.exercise_id = e.exercise_id
        INNER JOIN muscle_groups mg ON e.muscle_group_id = mg.muscle_group_id
        WHERE wp.plan_id = %s
    """
    params = [plan_id]

    if day_of_week and day_of_week != "All Days":
        query += " AND pe.day_of_week = %s"
        params.append(day_of_week)

    if body_region and body_region != "All":
        query += " AND mg.body_region = %s"
        params.append(body_region)

    query += """
        GROUP BY mg.muscle_group_id, mg.name, mg.body_region
        ORDER BY total_target_sets DESC, mg.name ASC;
    """
    return _execute_select(query, tuple(params))


# =============================================================================
# 4. MOST-PROGRAMMED EXERCISES LEADERBOARD (4-TABLE JOIN + DERIVED RESULT #2)
# =============================================================================

def get_popular_exercises(muscle_group=None, equipment=None, difficulty=None, top_n=10):
    """
    Rank exercises across all ACTIVE workout plans by how many plans include them
    and their average prescribed sets/reps.
    Joins 4 tables: exercises -> muscle_groups -> plan_exercises -> workout_plans.
    """
    query = """
        SELECT
            e.exercise_id,
            e.name AS exercise_name,
            mg.name AS muscle_group,
            e.equipment,
            e.difficulty,
            COUNT(DISTINCT wp.plan_id) AS active_plan_count,
            COUNT(pe.plan_exercise_id) AS total_weekly_slots,
            ROUND(AVG(pe.target_sets), 1) AS avg_target_sets,
            ROUND(AVG(pe.target_reps), 1) AS avg_target_reps
        FROM exercises e
        INNER JOIN muscle_groups mg ON e.muscle_group_id = mg.muscle_group_id
        INNER JOIN plan_exercises pe ON e.exercise_id = pe.exercise_id
        INNER JOIN workout_plans wp ON pe.plan_id = wp.plan_id
        WHERE wp.is_active = TRUE
    """
    params = []

    if muscle_group and muscle_group != "All":
        query += " AND mg.name = %s"
        params.append(muscle_group)

    if equipment and equipment != "All":
        query += " AND e.equipment = %s"
        params.append(equipment)

    if difficulty and difficulty != "All":
        query += " AND e.difficulty = %s"
        params.append(difficulty)

    query += """
        GROUP BY e.exercise_id, e.name, mg.name, e.equipment, e.difficulty
        ORDER BY active_plan_count DESC, avg_target_sets DESC, e.name ASC
        LIMIT %s;
    """
    params.append(int(top_n))
    return _execute_select(query, tuple(params))


# =============================================================================
# 5. INTERACTIVE EXERCISE LIBRARY SEARCH (USER-CONTROLLED QUERY #1)
# =============================================================================

def search_exercises(keyword=None, muscle_group=None, equipment=None, difficulty=None):
    """
    Search the exercise catalog by partial name match and optional exact filters.
    """
    query = """
        SELECT
            e.exercise_id,
            e.name AS exercise_name,
            mg.name AS muscle_group,
            mg.body_region,
            e.equipment,
            e.difficulty
        FROM exercises e
        INNER JOIN muscle_groups mg ON e.muscle_group_id = mg.muscle_group_id
        WHERE 1 = 1
    """
    params = []

    if keyword and keyword.strip():
        query += " AND e.name LIKE %s"
        params.append(f"%{keyword.strip()}%")

    if muscle_group and muscle_group != "All":
        query += " AND mg.name = %s"
        params.append(muscle_group)

    if equipment and equipment != "All":
        query += " AND e.equipment = %s"
        params.append(equipment)

    if difficulty and difficulty != "All":
        query += " AND e.difficulty = %s"
        params.append(difficulty)

    query += " ORDER BY mg.name ASC, e.name ASC;"
    return _execute_select(query, tuple(params))


# =============================================================================
# 6. PLAN BUILDER CRUD OPERATIONS (CREATE, UPDATE, DELETE)
# =============================================================================

def add_exercise_to_plan(plan_id, exercise_id, day_of_week, target_sets, target_reps):
    """
    CREATE: Schedule a new exercise on a specific day of a workout plan.
    Returns (success: bool, message: str).
    """
    query = """
        INSERT INTO plan_exercises (plan_id, exercise_id, day_of_week, target_sets, target_reps)
        VALUES (%s, %s, %s, %s, %s);
    """
    conn = get_mysql_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(query, (plan_id, exercise_id, day_of_week, int(target_sets), int(target_reps)))
        conn.commit()
        return True, "Exercise added to workout plan successfully!"
    except IntegrityError as err:
        conn.rollback()
        if err.errno == 1062:  # Duplicate entry for UNIQUE (plan_id, exercise_id, day_of_week)
            return False, f"That exercise is already scheduled on {day_of_week} for this plan."
        return False, f"Database constraint error: {err.msg}"
    except Error as err:
        conn.rollback()
        return False, f"Could not add exercise: {err.msg}"
    finally:
        cursor.close()
        conn.close()


def update_plan_exercise(plan_exercise_id, target_sets, target_reps, day_of_week=None):
    """
    UPDATE: Modify target sets, target reps, and optionally the day of a scheduled exercise.
    Returns (success: bool, message: str).
    """
    if day_of_week:
        query = """
            UPDATE plan_exercises
            SET target_sets = %s, target_reps = %s, day_of_week = %s
            WHERE plan_exercise_id = %s;
        """
        params = (int(target_sets), int(target_reps), day_of_week, plan_exercise_id)
    else:
        query = """
            UPDATE plan_exercises
            SET target_sets = %s, target_reps = %s
            WHERE plan_exercise_id = %s;
        """
        params = (int(target_sets), int(target_reps), plan_exercise_id)

    conn = get_mysql_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(query, params)
        conn.commit()
        if cursor.rowcount == 0:
            return False, "No matching scheduled exercise was found (or values were unchanged)."
        return True, "Exercise targets updated successfully!"
    except IntegrityError as err:
        conn.rollback()
        if err.errno == 1062:
            return False, f"That exercise is already scheduled on {day_of_week} for this plan."
        return False, f"Database constraint error: {err.msg}"
    except Error as err:
        conn.rollback()
        return False, f"Could not update exercise: {err.msg}"
    finally:
        cursor.close()
        conn.close()


def delete_plan_exercise(plan_exercise_id):
    """
    DELETE: Remove a scheduled exercise entry from a workout plan.
    Returns (success: bool, message: str).
    """
    query = "DELETE FROM plan_exercises WHERE plan_exercise_id = %s;"
    conn = get_mysql_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(query, (plan_exercise_id,))
        conn.commit()
        if cursor.rowcount == 0:
            return False, "No matching scheduled exercise was found to delete."
        return True, "Exercise removed from workout plan!"
    except Error as err:
        conn.rollback()
        return False, f"Could not delete exercise: {err.msg}"
    finally:
        cursor.close()
        conn.close()


# =============================================================================
# QUICK SELF-TEST (RUNS ONLY WHEN EXECUTED DIRECTLY)
# =============================================================================

if __name__ == "__main__":
    print("--- 1. Users ---")
    users = get_all_users()
    print(f"Found {len(users)} users. First user: {users[0]['username']}")

    print("\n--- 2. Weekly Schedule (Alex, Plan 1, Mon only) ---")
    sched = get_weekly_schedule(user_id=1, plan_id=1, day_of_week="Mon")
    for row in sched:
        print(f"  {row['day_of_week']} | {row['exercise_name']} ({row['muscle_group']}): {row['target_sets']}x{row['target_reps']}")

    print("\n--- 3. Muscle Group Volume (Plan 1) ---")
    vol = get_muscle_group_volume(plan_id=1)
    for row in vol:
        print(f"  {row['muscle_group']} ({row['body_region']}): {row['total_target_sets']} sets, {row['total_target_reps']} reps")

    print("\n--- 4. Top 5 Popular Exercises (Active Plans Only) ---")
    pop = get_popular_exercises(top_n=5)
    for row in pop:
        print(f"  {row['exercise_name']}: in {row['active_plan_count']} active plans (avg {row['avg_target_sets']} sets)")

    print("\n--- 5. Search Exercise Library (keyword='Press') ---")
    found = search_exercises(keyword="Press")
    for row in found:
        print(f"  {row['exercise_name']} | {row['muscle_group']} | {row['equipment']}")

    print("\n--- 6. CRUD Round-Trip Test (Add -> Update -> Delete on Plan 1, Sun) ---")
    ok, msg = add_exercise_to_plan(plan_id=1, exercise_id=20, day_of_week="Sun", target_sets=3, target_reps=15)
    print("  CREATE:", ok, msg)

    # Verify duplicate protection works
    ok_dup, msg_dup = add_exercise_to_plan(plan_id=1, exercise_id=20, day_of_week="Sun", target_sets=3, target_reps=15)
    print("  DUPLICATE CHECK:", ok_dup, msg_dup)

    # Grab the newly created row's ID, update it, then delete it to leave seed data clean
    sun_rows = get_weekly_schedule(user_id=1, plan_id=1, day_of_week="Sun")
    if sun_rows:
        new_id = sun_rows[0]["plan_exercise_id"]
        print("  UPDATE:", *update_plan_exercise(new_id, target_sets=4, target_reps=20))
        print("  DELETE:", *delete_plan_exercise(new_id))