from datetime import date, datetime, timedelta
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from backend.sql_queries import (
    add_exercise_to_plan,
    delete_plan_exercise,
    get_all_exercises,
    get_all_users,
    get_filter_options,
    get_muscle_group_volume,
    get_popular_exercises,
    get_user_plans,
    get_weekly_schedule,
    search_exercises,
    update_plan_exercise,
)
from backend.nosql_queries import (
    get_user_recovery_checkins,
    get_user_workout_logs,
    get_workout_summary_stats,
    log_recovery_checkin,
    log_workout_session,
)

# ---------------------------------------------------------------------------
# 1. Page Configuration & Session State Initialization
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="FitTrack | Workout & Fitness Analytics",
    page_icon="🏋️",
    layout="wide",
)

DAYS_OF_WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

# Initialize session_state keys used across reruns
if "draft_exercises" not in st.session_state:
    st.session_state["draft_exercises"] = []
if "plan_builder_feedback" not in st.session_state:
    st.session_state["plan_builder_feedback"] = None


# ---------------------------------------------------------------------------
# 2. Load Shared Live Metadata from MySQL
# ---------------------------------------------------------------------------
try:
    users = get_all_users()
    all_exercises = get_all_exercises()
    filter_options = get_filter_options()
except Exception as err:
    st.error(
        "Could not connect to MySQL. Confirm MySQL is running, `.env` is configured, "
        f"and `schema.sql` + `seed.sql` have been loaded.\n\nDetails: {err}"
    )
    st.stop()

if not users:
    st.warning("No users found in MySQL. Run `db/sql/seed.sql` first.")
    st.stop()


# ---------------------------------------------------------------------------
# 3. Global Sidebar (Live Database-Backed Filters)
# ---------------------------------------------------------------------------
st.sidebar.title("🏋️ FitTrack")
st.sidebar.caption("MySQL + MongoDB Fitness Analytics")
st.sidebar.divider()

# User selector (live from MySQL users table)
selected_user = st.sidebar.selectbox(
    "Active User",
    options=users,
    format_func=lambda u: f"{u['username']} ({u['fitness_goal'].title()})",
)
user_id = selected_user["user_id"]

# Plan selector (live from MySQL workout_plans table for the chosen user)
user_plans = get_user_plans(user_id)
if user_plans:
    selected_plan = st.sidebar.selectbox(
        "Workout Plan",
        options=user_plans,
        format_func=lambda p: f"{p['plan_name']} {'(Active)' if p['is_active'] else '(Inactive)'}",
    )
    plan_id = selected_plan["plan_id"]
    plan_name = selected_plan["plan_name"]
else:
    selected_plan = None
    plan_id = None
    plan_name = "No Plan"
    st.sidebar.warning("This user has no workout plans yet.")

# Day-of-week filter (drives MySQL schedule & volume queries)
selected_day = st.sidebar.selectbox(
    "Day of Week Filter",
    options=["All Days"] + DAYS_OF_WEEK,
)

st.sidebar.divider()
st.sidebar.subheader("MongoDB Date Range")

# Date range filter (drives MongoDB indexed workout_logs & recovery_checkins queries)
range_preset = st.sidebar.selectbox(
    "Time Window",
    options=["Last 7 Days", "Last 14 Days", "Last 30 Days", "Last 90 Days", "Custom"],
    index=2,  # Default to Last 30 Days
)

today = date.today()
if range_preset == "Custom":
    start_date = st.sidebar.date_input("Start Date", value=today - timedelta(days=30))
    end_date = st.sidebar.date_input("End Date", value=today)
    if start_date > end_date:
        st.sidebar.error("Start Date cannot be after End Date.")
        start_date, end_date = end_date, start_date
else:
    days_map = {
        "Last 7 Days": 7,
        "Last 14 Days": 14,
        "Last 30 Days": 30,
        "Last 90 Days": 90,
    }
    end_date = today
    start_date = today - timedelta(days=days_map[range_preset])

st.sidebar.caption(f"Showing logs from **{start_date}** to **{end_date}**")
st.sidebar.divider()
st.sidebar.caption(
    f"**Email:** {selected_user['email']}  \n"
    f"**Goal:** {selected_user['fitness_goal'].title()}"
)


# ---------------------------------------------------------------------------
# 4. Main Header & Navigation Tabs
# ---------------------------------------------------------------------------
st.title("FitTrack — Workout & Fitness Log")
st.caption(
    f"Profile: **{selected_user['username']}** | "
    f"Plan: **{plan_name}** | "
    f"Schedule Filter: **{selected_day}**"
)

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "📅 My Workout Plan",
        "🛠️ Plan Builder",
        "📚 Exercise Library",
        "📝 Log Workout & Check-In",
        "📊 Analytics & Visualizations",
    ]
)


# ===========================================================================
# TAB 1: My Workout Plan (MySQL 5-Table Join)
# ===========================================================================
with tab1:
    st.subheader(f"Weekly Schedule — {plan_name}")
    st.caption(
        "Powered live by a 5-table MySQL join "
        "(`users` → `workout_plans` → `plan_exercises` → `exercises` → `muscle_groups`)."
    )

    if plan_id is None:
        st.info("Select a user with an existing workout plan to view their schedule.")
    else:
        schedule_rows = get_weekly_schedule(user_id, plan_id, selected_day)

        if not schedule_rows:
            st.info(
                f"No exercises scheduled for **{plan_name}** on **{selected_day}**. "
                "Head to the **Plan Builder** tab to add exercises."
            )
        else:
            df_schedule = pd.DataFrame(schedule_rows)

            # Top-line summary metrics
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Scheduled Exercises", len(df_schedule))
            c2.metric("Training Days", df_schedule["day_of_week"].nunique())
            c3.metric("Total Target Sets", int(df_schedule["target_sets"].sum()))
            c4.metric("Total Target Reps", f"{int(df_schedule['total_target_reps'].sum()):,}")

            # Clean display table
            display_df = df_schedule[
                [
                    "day_of_week",
                    "exercise_name",
                    "muscle_group",
                    "body_region",
                    "equipment",
                    "difficulty",
                    "target_sets",
                    "target_reps",
                    "total_target_reps",
                ]
            ].rename(
                columns={
                    "day_of_week": "Day",
                    "exercise_name": "Exercise",
                    "muscle_group": "Muscle Group",
                    "body_region": "Body Region",
                    "equipment": "Equipment",
                    "difficulty": "Difficulty",
                    "target_sets": "Sets",
                    "target_reps": "Reps / Sec",
                    "total_target_reps": "Total Reps",
                }
            )
            st.dataframe(display_df, use_container_width=True, hide_index=True)


# ===========================================================================
# TAB 2: Plan Builder (MySQL CRUD — Create, Update, Delete)
# ===========================================================================
with tab2:
    st.subheader(f"Plan Builder — {plan_name}")
    st.caption("Add, update, or remove scheduled exercises directly in MySQL (`plan_exercises`).")

    # Show flash message from the previous Create/Update/Delete action (if any)
    if st.session_state["plan_builder_feedback"]:
        ok, msg = st.session_state["plan_builder_feedback"]
        if ok:
            st.success(msg)
        else:
            st.error(msg)
        st.session_state["plan_builder_feedback"] = None

    if plan_id is None:
        st.info("This user has no workout plan to edit.")
    else:
        # --- CREATE: Add Exercise to Plan ---
        with st.expander("➕ Add Exercise to Plan", expanded=True):
            with st.form("add_exercise_form", clear_on_submit=False):
                f1, f2, f3, f4 = st.columns([3, 1.2, 1, 1])

                chosen_ex = f1.selectbox(
                    "Exercise",
                    options=all_exercises,
                    format_func=lambda e: f"{e['name']} ({e['muscle_group']} • {e['equipment']})",
                )
                default_day_idx = (
                    DAYS_OF_WEEK.index(selected_day) if selected_day in DAYS_OF_WEEK else 0
                )
                chosen_day = f2.selectbox("Day", options=DAYS_OF_WEEK, index=default_day_idx)
                chosen_sets = f3.number_input("Target Sets", min_value=1, max_value=20, value=3, step=1)
                chosen_reps = f4.number_input("Target Reps", min_value=1, max_value=120, value=10, step=1)

                submitted_add = st.form_submit_button("Add to Plan", type="primary")
                if submitted_add:
                    ok, msg = add_exercise_to_plan(
                        plan_id=plan_id,
                        exercise_id=chosen_ex["exercise_id"],
                        day_of_week=chosen_day,
                        target_sets=chosen_sets,
                        target_reps=chosen_reps,
                    )
                    st.session_state["plan_builder_feedback"] = (ok, msg)
                    st.rerun()

        st.divider()

        # --- UPDATE & DELETE: Inline Controls for Existing Scheduled Exercises ---
        st.markdown(f"#### Edit or Remove Scheduled Exercises ({selected_day})")
        current_rows = get_weekly_schedule(user_id, plan_id, selected_day)

        if not current_rows:
            st.info("No exercises scheduled for this filter. Use the form above to add one.")
        else:
            # Column headers
            h1, h2, h3, h4, h5, h6 = st.columns([1.1, 2.8, 1.1, 1.1, 0.9, 0.9])
            h1.markdown("**Day**")
            h2.markdown("**Exercise**")
            h3.markdown("**Sets**")
            h4.markdown("**Reps**")
            h5.markdown("**Save**")
            h6.markdown("**Remove**")

            for row in current_rows:
                pe_id = row["plan_exercise_id"]
                c1, c2, c3, c4, c5, c6 = st.columns([1.1, 2.8, 1.1, 1.1, 0.9, 0.9])

                new_day = c1.selectbox(
                    "Day",
                    options=DAYS_OF_WEEK,
                    index=DAYS_OF_WEEK.index(row["day_of_week"]),
                    key=f"edit_day_{pe_id}",
                    label_visibility="collapsed",
                )
                c2.markdown(
                    f"**{row['exercise_name']}**  \n"
                    f"<span style='color:gray;font-size:0.85em;'>{row['muscle_group']} • {row['equipment']}</span>",
                    unsafe_allow_html=True,
                )
                new_sets = c3.number_input(
                    "Sets",
                    min_value=1,
                    max_value=20,
                    value=int(row["target_sets"]),
                    step=1,
                    key=f"edit_sets_{pe_id}",
                    label_visibility="collapsed",
                )
                new_reps = c4.number_input(
                    "Reps",
                    min_value=1,
                    max_value=120,
                    value=int(row["target_reps"]),
                    step=1,
                    key=f"edit_reps_{pe_id}",
                    label_visibility="collapsed",
                )

                if c5.button("Save", key=f"save_btn_{pe_id}", use_container_width=True):
                    ok, msg = update_plan_exercise(
                        plan_exercise_id=pe_id,
                        target_sets=new_sets,
                        target_reps=new_reps,
                        day_of_week=new_day,
                    )
                    st.session_state["plan_builder_feedback"] = (ok, msg)
                    st.rerun()

                if c6.button("Delete", key=f"del_btn_{pe_id}", use_container_width=True):
                    ok, msg = delete_plan_exercise(pe_id)
                    st.session_state["plan_builder_feedback"] = (ok, msg)
                    st.rerun()


# ===========================================================================
# TAB 3: Exercise Library (MySQL Parameterized Search & Multi-Filter)
# ===========================================================================
with tab3:
    st.subheader("Exercise Library")
    st.caption("Search and filter the normalized MySQL `exercises` + `muscle_groups` catalog.")

    s1, s2, s3, s4 = st.columns([2.2, 1.3, 1.3, 1.2])
    keyword = s1.text_input("Keyword Search", placeholder="e.g., Press, Squat, Row, Barbell...")
    mg_filter = s2.selectbox("Muscle Group", options=["All"] + filter_options["muscle_groups"])
    eq_filter = s3.selectbox("Equipment", options=["All"] + filter_options["equipment"])
    diff_filter = s4.selectbox("Difficulty", options=["All"] + filter_options["difficulties"])

    matching_exercises = search_exercises(
        keyword=keyword,
        muscle_group=mg_filter,
        equipment=eq_filter,
        difficulty=diff_filter,
    )

    st.caption(f"Showing **{len(matching_exercises)}** matching exercise(s).")

    if not matching_exercises:
        st.info("No exercises match your current filters. Try clearing one of the dropdowns.")
    else:
        df_lib = pd.DataFrame(matching_exercises)[
            ["exercise_name", "muscle_group", "body_region", "equipment", "difficulty"]
        ].rename(
            columns={
                "exercise_name": "Exercise",
                "muscle_group": "Muscle Group",
                "body_region": "Body Region",
                "equipment": "Equipment",
                "difficulty": "Difficulty",
            }
        )
        st.dataframe(df_lib, use_container_width=True, hide_index=True)


# ===========================================================================
# TAB 4: Log Workout & Recovery Check-In (MongoDB Flexible Document Writes)
# ===========================================================================
with tab4:
    st.subheader("Log Workout Session & Daily Recovery Check-In")
    st.caption(
        "Writes variable, nested documents directly to MongoDB "
        "(`workout_logs` and `recovery_checkins`) linked to the active MySQL user."
    )

    log_mode = st.radio(
        "Select Form",
        options=["🏋️ Log Completed Workout", "🩺 Daily Recovery Check-In"],
        horizontal=True,
    )
    st.divider()

    # -----------------------------------------------------------------------
    # Form A: Log Completed Workout -> MongoDB workout_logs
    # -----------------------------------------------------------------------
    if log_mode == "🏋️ Log Completed Workout":
        st.markdown("#### Step 1: Add Exercises to This Session")
        st.caption(
            "Pick an exercise and set type below. Weighted lifts store `weight_lbs` + `reps`, "
            "bodyweight lifts store `reps` + optional `added_weight_lbs`, and timed holds store `duration_seconds`."
        )

        # Builder to stage variable-schema exercises in session_state before saving
        ex_c1, ex_c2, ex_c3 = st.columns([2.5, 1.8, 1])
        stage_ex = ex_c1.selectbox(
            "Exercise",
            options=all_exercises,
            format_func=lambda e: f"{e['name']} ({e['muscle_group']})",
            key="stage_ex_select",
        )
        set_type = ex_c2.selectbox(
            "Tracking Style",
            options=["Weighted (lbs & reps)", "Bodyweight (reps)", "Timed Hold (seconds)"],
            key="stage_set_type",
        )
        num_sets = ex_c3.number_input("Sets", min_value=1, max_value=10, value=3, key="stage_num_sets")

        m1, m2, m3, m4 = st.columns([1.2, 1.2, 1.2, 2])
        if set_type == "Timed Hold (seconds)":
            hold_sec = m1.number_input("Hold (sec)", min_value=10, max_value=600, value=60, step=5)
            set_note = m4.text_input("Optional Set Note", placeholder="e.g., Core braced cleanly")
        elif set_type == "Bodyweight (reps)":
            bw_reps = m1.number_input("Reps per Set", min_value=1, max_value=100, value=10, step=1)
            added_lbs = m2.number_input("Added Belt Weight (lbs)", min_value=0, max_value=200, value=0, step=5)
            set_rpe = m3.number_input("Avg RPE", min_value=5.0, max_value=10.0, value=8.0, step=0.5)
            set_note = m4.text_input("Optional Set Note", placeholder="e.g., Strict form")
        else:
            lift_lbs = m1.number_input("Weight (lbs)", min_value=5, max_value=1000, value=135, step=5)
            lift_reps = m2.number_input("Reps per Set", min_value=1, max_value=50, value=8, step=1)
            set_rpe = m3.number_input("Avg RPE", min_value=5.0, max_value=10.0, value=8.0, step=0.5)
            set_note = m4.text_input("Optional Set Note", placeholder="e.g., New PR on top set!")

        btn_add_col, btn_clr_col = st.columns([1.5, 4])
        if btn_add_col.button("➕ Add Exercise to Session", use_container_width=True):
            sets_list = []
            for i in range(1, int(num_sets) + 1):
                if set_type == "Timed Hold (seconds)":
                    entry = {"set_num": i, "duration_seconds": int(hold_sec)}
                elif set_type == "Bodyweight (reps)":
                    entry = {"set_num": i, "reps": int(bw_reps), "rpe": float(set_rpe)}
                    if added_lbs > 0:
                        entry["added_weight_lbs"] = int(added_lbs)
                else:
                    entry = {
                        "set_num": i,
                        "weight_lbs": int(lift_lbs),
                        "reps": int(lift_reps),
                        "rpe": float(set_rpe),
                    }
                if i == int(num_sets) and set_note.strip():
                    entry["note"] = set_note.strip()
                sets_list.append(entry)

            st.session_state["draft_exercises"].append(
                {
                    "exercise_id": stage_ex["exercise_id"],
                    "exercise_name": stage_ex["name"],
                    "muscle_group": stage_ex["muscle_group"],
                    "sets": sets_list,
                }
            )

        if st.session_state["draft_exercises"] and btn_clr_col.button("Clear Queued Exercises"):
            st.session_state["draft_exercises"] = []
            st.rerun()

        # Preview currently queued exercises
        if st.session_state["draft_exercises"]:
            st.markdown("**Queued Exercises for This Workout:**")
            for idx, item in enumerate(st.session_state["draft_exercises"], start=1):
                first_set = item["sets"][0]
                if "duration_seconds" in first_set:
                    summary = f"{len(item['sets'])} sets × {first_set['duration_seconds']}s hold"
                elif "weight_lbs" in first_set:
                    summary = (
                        f"{len(item['sets'])} sets × {first_set['reps']} reps "
                        f"@ {first_set['weight_lbs']} lbs (RPE {first_set['rpe']})"
                    )
                else:
                    extra = f" (+{first_set['added_weight_lbs']} lbs)" if "added_weight_lbs" in first_set else ""
                    summary = f"{len(item['sets'])} sets × {first_set['reps']} reps bodyweight{extra}"
                st.write(f"{idx}. **{item['exercise_name']}** ({item['muscle_group']}) — {summary}")
        else:
            st.info("Add at least one exercise above before saving your workout.")

        st.divider()
        st.markdown("#### Step 2: Session Details & Save to MongoDB")

        # Optional cardio finisher toggle (outside form so toggling reveals inputs immediately)
        include_cardio = st.checkbox("Include Optional Cardio Finisher")
        cardio_finisher = None
        if include_cardio:
            cf1, cf2, cf3 = st.columns([2, 1, 1.5])
            cardio_type = cf1.selectbox(
                "Cardio Type",
                options=["Incline Treadmill Walk", "Rowing Machine", "Assault Bike", "Outdoor Easy Run"],
            )
            cardio_mins = cf2.number_input("Cardio Minutes", min_value=5, max_value=120, value=15)
            if cardio_type == "Incline Treadmill Walk":
                incline = cf3.number_input("Incline (%)", min_value=0, max_value=20, value=10)
                cardio_finisher = {
                    "type": cardio_type,
                    "duration_minutes": int(cardio_mins),
                    "incline_pct": int(incline),
                }
            elif cardio_type == "Rowing Machine":
                meters = cf3.number_input("Distance (meters)", min_value=250, max_value=20000, value=2500, step=250)
                cardio_finisher = {
                    "type": cardio_type,
                    "duration_minutes": int(cardio_mins),
                    "distance_meters": int(meters),
                }
            elif cardio_type == "Assault Bike":
                cals = cf3.number_input("Calories Burned", min_value=10, max_value=1000, value=115, step=5)
                cardio_finisher = {
                    "type": cardio_type,
                    "duration_minutes": int(cardio_mins),
                    "calories_burned": int(cals),
                }
            else:
                miles = cf3.number_input("Distance (miles)", min_value=0.5, max_value=26.2, value=2.5, step=0.5)
                cardio_finisher = {
                    "type": cardio_type,
                    "duration_minutes": int(cardio_mins),
                    "distance_miles": float(miles),
                }

        with st.form("save_workout_form"):
            w1, w2, w3 = st.columns(3)
            session_dt = w1.date_input("Session Date", value=date.today())
            duration_min = w2.number_input("Total Duration (min)", min_value=10, max_value=240, value=60, step=5)
            overall_rpe = w3.slider("Overall Session RPE", min_value=5.0, max_value=10.0, value=8.0, step=0.5)
            session_notes = st.text_area(
                "Optional Session Notes",
                placeholder="How did the session feel? Leave blank to omit the `notes` field in MongoDB.",
            )

            save_workout_btn = st.form_submit_button("Save Workout Session to MongoDB", type="primary")
            if save_workout_btn:
                # Preserve current clock time when logging for today
                ts = datetime.now() if session_dt == date.today() else session_dt
                ok, msg, inserted_id = log_workout_session(
                    user_id=user_id,
                    plan_id=plan_id,
                    plan_name=plan_name,
                    duration_minutes=duration_min,
                    overall_rpe=overall_rpe,
                    logged_exercises=st.session_state["draft_exercises"],
                    session_date=ts,
                    notes=session_notes,
                    cardio_finisher=cardio_finisher,
                )
                if ok:
                    st.session_state["draft_exercises"] = []
                    st.success(f"{msg} (MongoDB `_id`: `{inserted_id}`)")
                else:
                    st.error(msg)

        # Quick live confirmation feed (proves persistence immediately on refresh)
        st.divider()
        st.markdown(f"#### Recent Workout Logs for {selected_user['username']} (Latest 5)")
        recent_logs = get_user_workout_logs(user_id=user_id, limit=5)
        if not recent_logs:
            st.info("No workout logs found in MongoDB for this user.")
        else:
            summary_rows = [
                {
                    "Date": log["session_date"].strftime("%Y-%m-%d %H:%M"),
                    "Plan": log.get("plan_name", "—"),
                    "Exercises": log["exercise_count"],
                    "Total Sets": log["total_sets"],
                    "Lifted Volume (lbs)": f"{log['total_volume_lbs']:,.0f}",
                    "Duration (min)": log.get("duration_minutes", 0),
                    "RPE": log.get("overall_rpe", 0),
                    "Cardio": log["cardio_finisher"]["type"] if "cardio_finisher" in log else "None",
                }
                for log in recent_logs
            ]
            st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)

    # -----------------------------------------------------------------------
    # Form B: Daily Recovery Check-In -> MongoDB recovery_checkins
    # -----------------------------------------------------------------------
    else:
        st.markdown("#### Submit Daily Recovery & Equipment Check-In")
        with st.form("recovery_checkin_form", clear_on_submit=True):
            r1, r2, r3, r4 = st.columns(4)
            chk_date = r1.date_input("Check-In Date", value=date.today())
            readiness = r2.slider("Readiness Score (1–10)", min_value=1, max_value=10, value=8)
            sleep_hrs = r3.number_input("Sleep Hours", min_value=0.0, max_value=16.0, value=7.5, step=0.5)
            energy = r4.selectbox("Energy Level", options=["high", "moderate", "low"], index=0)

            r5, r6 = st.columns(2)
            sore_muscles = r5.multiselect(
                "Sore Muscle Groups (Optional)",
                options=filter_options["muscle_groups"],
            )
            gym_loc = r6.selectbox(
                "Gym Location",
                options=["Commercial Gym", "Home Gym", "Campus Rec Center", "Hotel / Travel Gym"],
            )

            r7, r8 = st.columns(2)
            avail_equip = r7.multiselect(
                "Available Equipment Today",
                options=[
                    "Barbell",
                    "Dumbbells",
                    "Squat Rack",
                    "Bench",
                    "Cables",
                    "Machines",
                    "Pull-up Bar",
                    "Kettlebell",
                    "Resistance Bands",
                ],
                default=["Barbell", "Dumbbells", "Bench"],
            )
            tags_raw = r8.text_input(
                "Optional Tags (comma-separated)",
                placeholder="e.g., well-rested, high-protein, deload-week",
            )
            chk_notes = st.text_area(
                "Optional Notes",
                placeholder="Any stiffness, travel constraints, or mobility notes?",
            )

            submit_chk = st.form_submit_button("Save Recovery Check-In to MongoDB", type="primary")
            if submit_chk:
                tags_list = [t.strip() for t in tags_raw.split(",") if t.strip()] if tags_raw else None
                ts = datetime.now() if chk_date == date.today() else chk_date
                ok, msg, inserted_id = log_recovery_checkin(
                    user_id=user_id,
                    readiness_score=readiness,
                    sleep_hours=sleep_hrs,
                    energy_level=energy,
                    sore_muscles=sore_muscles,
                    gym_location=gym_loc,
                    available_equipment=avail_equip,
                    checkin_date=ts,
                    tags=tags_list,
                    notes=chk_notes,
                )
                if ok:
                    st.success(f"{msg} (MongoDB `_id`: `{inserted_id}`)")
                else:
                    st.error(msg)

        # Quick live confirmation feed (latest 5 check-ins)
        st.divider()
        st.markdown(f"#### Recent Recovery Check-Ins for {selected_user['username']} (Latest 5)")
        recent_checkins = get_user_recovery_checkins(user_id=user_id)[:5]
        if not recent_checkins:
            st.info("No recovery check-ins found in MongoDB for this user.")
        else:
            chk_rows = [
                {
                    "Date": c["checkin_date"].strftime("%Y-%m-%d %H:%M"),
                    "Readiness": f"{c['readiness_score']}/10",
                    "Sleep (hrs)": c["sleep_hours"],
                    "Energy": c["energy_level"].title(),
                    "Sore Muscles": ", ".join(c.get("sore_muscles", [])) or "None",
                    "Location": c.get("gym_location", "—"),
                    "Tags": ", ".join(c.get("tags", [])) or "—",
                }
                for c in recent_checkins
            ]
            st.dataframe(pd.DataFrame(chk_rows), use_container_width=True, hide_index=True)


# ===========================================================================
# TAB 5: Analytics & Dynamic Visualizations (3 Live Plotly Outputs)
# ===========================================================================
with tab5:
    st.subheader("Analytics & Dynamic Visualizations")
    st.caption(
        "All three visualizations query MySQL and MongoDB live—adjust the sidebar or "
        "in-chart controls, or edit data in Plan Builder / Log Workout to watch them update."
    )

    # -----------------------------------------------------------------------
    # OUTPUT 1: Muscle Group Volume & Balance Dashboard (MySQL — 4 Tables)
    # -----------------------------------------------------------------------
    st.markdown("### 1. Muscle Group Volume & Balance Dashboard (MySQL)")
    st.caption(
        f"Live 4-table MySQL aggregation (`workout_plans` → `plan_exercises` → `exercises` → `muscle_groups`) "
        f"for **{plan_name}** ({selected_day})."
    )

    if plan_id is None:
        st.info("Select a user with an active workout plan in the sidebar to view volume analytics.")
    else:
        v_col1, v_col2 = st.columns([1.5, 1.5])
        metric_choice = v_col1.radio(
            "Display Metric",
            options=["Total Target Sets", "Total Target Reps"],
            horizontal=True,
            key="vol_metric_toggle",
        )
        region_filter = v_col2.selectbox(
            "Body Region Filter",
            options=["All"] + filter_options["body_regions"],
            key="vol_region_filter",
        )

        volume_rows = get_muscle_group_volume(
            plan_id=plan_id,
            day_of_week=selected_day,
            body_region=region_filter,
        )

        if not volume_rows:
            st.info(
                f"No scheduled exercises found for **{plan_name}** "
                f"(Day: **{selected_day}**, Region: **{region_filter}**)."
            )
        else:
            df_vol = pd.DataFrame(volume_rows)
            df_vol["total_target_sets"] = pd.to_numeric(df_vol["total_target_sets"])
            df_vol["total_target_reps"] = pd.to_numeric(df_vol["total_target_reps"])
            df_vol["scheduled_exercises"] = pd.to_numeric(df_vol["scheduled_exercises"])

            y_col = "total_target_sets" if metric_choice == "Total Target Sets" else "total_target_reps"

            fig_vol = px.bar(
                df_vol,
                x="muscle_group",
                y=y_col,
                color="body_region",
                text=y_col,
                hover_data={
                    "muscle_group": False,
                    "body_region": True,
                    "scheduled_exercises": True,
                    "total_target_sets": True,
                    "total_target_reps": ":,",
                },
                labels={
                    "muscle_group": "Muscle Group",
                    "body_region": "Body Region",
                    "total_target_sets": "Total Target Sets",
                    "total_target_reps": "Total Target Reps",
                    "scheduled_exercises": "Scheduled Exercises",
                },
                title=f"{metric_choice} by Muscle Group — {plan_name} ({selected_day})",
            )
            fig_vol.update_traces(textposition="outside")
            fig_vol.update_layout(
                xaxis_title="Muscle Group",
                yaxis_title=metric_choice,
                legend_title="Body Region",
                margin=dict(t=50, b=20),
            )
            st.plotly_chart(fig_vol, use_container_width=True)

            # Summary metrics table underneath (shows Sets and Reps side by side)
            vol_table = df_vol[
                [
                    "muscle_group",
                    "body_region",
                    "scheduled_exercises",
                    "total_target_sets",
                    "total_target_reps",
                ]
            ].rename(
                columns={
                    "muscle_group": "Muscle Group",
                    "body_region": "Body Region",
                    "scheduled_exercises": "Exercises",
                    "total_target_sets": "Total Target Sets",
                    "total_target_reps": "Total Target Reps",
                }
            )
            st.dataframe(vol_table, use_container_width=True, hide_index=True)

    st.divider()

    # -----------------------------------------------------------------------
    # OUTPUT 2: Most-Programmed Exercises Leaderboard (MySQL — 4 Tables)
    # -----------------------------------------------------------------------
    st.markdown("### 2. Most-Programmed Exercises Leaderboard (MySQL)")
    st.caption(
        "Live 4-table MySQL ranking (`exercises` → `muscle_groups` → `plan_exercises` → `workout_plans`) "
        "counting distinct **active** plans (`is_active = TRUE`) and average prescribed sets."
    )

    l1, l2, l3, l4 = st.columns([1.3, 1.3, 1.2, 1.4])
    lb_mg = l1.selectbox(
        "Muscle Group",
        options=["All"] + filter_options["muscle_groups"],
        key="lb_mg_filter",
    )
    lb_eq = l2.selectbox(
        "Equipment",
        options=["All"] + filter_options["equipment"],
        key="lb_eq_filter",
    )
    lb_diff = l3.selectbox(
        "Difficulty",
        options=["All"] + filter_options["difficulties"],
        key="lb_diff_filter",
    )
    top_n = l4.slider("Show Top N Exercises", min_value=5, max_value=15, value=10, step=1, key="lb_top_n")

    popular_rows = get_popular_exercises(
        top_n=top_n,
        muscle_group=lb_mg,
        equipment=lb_eq,
        difficulty=lb_diff,
    )

    if not popular_rows:
        st.info("No exercises match those leaderboard filters. Try broadening one of the dropdowns.")
    else:
        df_pop = pd.DataFrame(popular_rows)
        df_pop["active_plan_count"] = pd.to_numeric(df_pop["active_plan_count"])
        df_pop["total_weekly_slots"] = pd.to_numeric(df_pop["total_weekly_slots"])
        df_pop["avg_target_sets"] = pd.to_numeric(df_pop["avg_target_sets"])

        # Reverse row order for horizontal bar chart so the #1 exercise sits at the top
        df_pop_chart = df_pop.iloc[::-1]

        fig_pop = px.bar(
            df_pop_chart,
            x="active_plan_count",
            y="exercise_name",
            color="muscle_group",
            orientation="h",
            text="active_plan_count",
            hover_data={
                "exercise_name": False,
                "muscle_group": True,
                "equipment": True,
                "difficulty": True,
                "active_plan_count": True,
                "total_weekly_slots": True,
                "avg_target_sets": True,
            },
            labels={
                "exercise_name": "Exercise",
                "active_plan_count": "Active Plans",
                "muscle_group": "Muscle Group",
                "equipment": "Equipment",
                "difficulty": "Difficulty",
                "total_weekly_slots": "Weekly Slots",
                "avg_target_sets": "Avg Target Sets",
            },
            title=f"Top {len(df_pop)} Most-Programmed Exercises Across Active Plans",
        )
        fig_pop.update_traces(textposition="outside")
        fig_pop.update_layout(
            xaxis_title="Number of Distinct Active Plans",
            yaxis_title="",
            xaxis=dict(dtick=1),
            legend_title="Muscle Group",
            height=max(320, len(df_pop) * 34 + 90),
            margin=dict(t=50, b=20),
        )
        st.plotly_chart(fig_pop, use_container_width=True)

        # Interactive sortable leaderboard table
        pop_table = df_pop[
            [
                "exercise_name",
                "muscle_group",
                "equipment",
                "difficulty",
                "active_plan_count",
                "total_weekly_slots",
                "avg_target_sets",
            ]
        ].rename(
            columns={
                "exercise_name": "Exercise",
                "muscle_group": "Muscle Group",
                "equipment": "Equipment",
                "difficulty": "Difficulty",
                "active_plan_count": "Active Plans",
                "total_weekly_slots": "Total Weekly Slots",
                "avg_target_sets": "Avg Target Sets",
            }
        )
        st.dataframe(pop_table, use_container_width=True, hide_index=True)

    st.divider()

    # -----------------------------------------------------------------------
    # OUTPUT 3: Workout Performance & Recovery Timeline (MongoDB — 2 Collections)
    # -----------------------------------------------------------------------
    st.markdown("### 3. Workout Performance & Recovery Timeline (MongoDB)")
    st.caption(
        f"Live MongoDB analytics for **{selected_user['username']}** from **{start_date}** to **{end_date}** "
        "(queries `workout_logs` via the `{ user_id: 1, session_date: -1 }` compound index and `recovery_checkins`)."
    )

    sore_filter = st.selectbox(
        "Filter Recovery Check-Ins by Sore Muscle Group (Optional)",
        options=["All"] + filter_options["muscle_groups"],
        key="recovery_sore_filter",
    )

    # Fetch live MongoDB data using sidebar user_id + date range
    workout_logs = get_user_workout_logs(
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
    )
    workout_stats = get_workout_summary_stats(
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
    )
    recovery_checkins = get_user_recovery_checkins(
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        sore_muscle=sore_filter,
    )

    # Dashboard KPI Cards (MongoDB $match/$group aggregation + recovery averages)
    avg_readiness = (
        round(sum(c["readiness_score"] for c in recovery_checkins) / len(recovery_checkins), 1)
        if recovery_checkins
        else 0.0
    )
    avg_sleep = (
        round(sum(c["sleep_hours"] for c in recovery_checkins) / len(recovery_checkins), 1)
        if recovery_checkins
        else 0.0
    )
    total_window_volume = sum(w["total_volume_lbs"] for w in workout_logs)

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Workouts Logged", workout_stats["total_sessions"])
    k2.metric("Total Lifted Volume", f"{total_window_volume:,.0f} lbs")
    k3.metric("Avg Session RPE", f"{workout_stats['avg_overall_rpe']} / 10")
    k4.metric("Avg Readiness", f"{avg_readiness} / 10")
    k5.metric("Avg Sleep", f"{avg_sleep} hrs")

    # --- Top Stacked Chart: Session Lifted Volume (workout_logs) ---
    if not workout_logs:
        st.info(
            f"No workout logs found for **{selected_user['username']}** between "
            f"**{start_date}** and **{end_date}**. Try widening the sidebar date range or logging a workout in Tab 4."
        )
    else:
        # MongoDB returns newest-first via index; sort ascending for left-to-right timeline
        df_w = pd.DataFrame(workout_logs).sort_values("session_date")
        fig_w = px.area(
            df_w,
            x="session_date",
            y="total_volume_lbs",
            markers=True,
            hover_data={
                "session_date": "|%b %d, %Y %H:%M",
                "plan_name": True,
                "total_volume_lbs": ":,.0f",
                "total_sets": True,
                "duration_minutes": True,
                "overall_rpe": True,
            },
            labels={
                "session_date": "Session Date",
                "total_volume_lbs": "Lifted Volume (lbs)",
                "plan_name": "Plan",
                "total_sets": "Total Sets",
                "duration_minutes": "Duration (min)",
                "overall_rpe": "Overall RPE",
            },
            title="Session Lifted Volume Over Time (MongoDB: workout_logs)",
        )
        fig_w.update_layout(
            xaxis_title="Date",
            yaxis_title="Total Volume (lbs)",
            height=300,
            margin=dict(t=45, b=20),
        )
        st.plotly_chart(fig_w, use_container_width=True)

    # --- Bottom Stacked Chart: Daily Readiness & Sleep Hours (recovery_checkins) ---
    if not recovery_checkins:
        st.info(
            f"No recovery check-ins found for **{selected_user['username']}** "
            f"(Range: **{start_date}** to **{end_date}**, Sore Muscle: **{sore_filter}**)."
        )
    else:
        df_r = pd.DataFrame(recovery_checkins).sort_values("checkin_date")
        df_r["sore_display"] = df_r["sore_muscles"].apply(
            lambda m: ", ".join(m) if isinstance(m, list) and m else "None"
        )

        fig_r = go.Figure()
        fig_r.add_trace(
            go.Scatter(
                x=df_r["checkin_date"],
                y=df_r["readiness_score"],
                mode="lines+markers",
                name="Readiness Score (1–10)",
                customdata=df_r[["energy_level", "sore_display", "gym_location"]],
                hovertemplate=(
                    "<b>%{x|%b %d, %Y}</b><br>"
                    "Readiness: %{y}/10<br>"
                    "Energy: %{customdata[0]}<br>"
                    "Sore: %{customdata[1]}<br>"
                    "Location: %{customdata[2]}<extra></extra>"
                ),
            )
        )
        fig_r.add_trace(
            go.Scatter(
                x=df_r["checkin_date"],
                y=df_r["sleep_hours"],
                mode="lines+markers",
                name="Sleep Hours",
                line=dict(dash="dot"),
                hovertemplate="<b>%{x|%b %d, %Y}</b><br>Sleep: %{y} hrs<extra></extra>",
            )
        )
        fig_r.update_layout(
            title=f"Daily Readiness Score & Sleep Hours (MongoDB: recovery_checkins | Sore: {sore_filter})",
            xaxis_title="Date",
            yaxis_title="Score (1–10) / Hours",
            yaxis=dict(range=[0, 11]),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            height=300,
            margin=dict(t=60, b=20),
        )
        st.plotly_chart(fig_r, use_container_width=True)

    # --- Expandable Session Log (Showcases MongoDB Variable Nested Documents) ---
    if workout_logs:
        st.markdown(f"#### Expandable Workout Session Logs ({len(workout_logs)} sessions in range)")
        st.caption(
            "Click any session below to inspect its embedded exercises, variable set schemas "
            "(weight/reps vs. bodyweight vs. timed holds), and optional cardio finishers."
        )

        for log in workout_logs:
            dt_label = log["session_date"].strftime("%a, %b %d, %Y • %I:%M %p")
            cardio_badge = f" | 🏃 {log['cardio_finisher']['type']}" if "cardio_finisher" in log else ""
            header = (
                f"{dt_label} — {log.get('plan_name', 'Workout')} | "
                f"{log['total_volume_lbs']:,.0f} lbs | {log['total_sets']} sets | "
                f"RPE {log.get('overall_rpe', '—')}{cardio_badge}"
            )

            with st.expander(header):
                meta_cols = st.columns(3)
                meta_cols[0].markdown(f"**Duration:** {log.get('duration_minutes', '—')} min")
                meta_cols[1].markdown(f"**Overall RPE:** {log.get('overall_rpe', '—')} / 10")
                meta_cols[2].markdown(f"**MongoDB `_id`:** `{log['_id']}`")

                if log.get("notes"):
                    st.info(f"**Session Notes:** {log['notes']}")

                for ex in log.get("logged_exercises", []):
                    st.markdown(f"**{ex['exercise_name']}** *({ex.get('muscle_group', '—')})*")
                    set_strings = []
                    for s in ex.get("sets", []):
                        if "duration_seconds" in s:
                            txt = f"Set {s['set_num']}: {s['duration_seconds']}s hold"
                        elif "weight_lbs" in s:
                            txt = f"Set {s['set_num']}: {s['weight_lbs']} lbs × {s['reps']} reps (RPE {s.get('rpe', '—')})"
                        else:
                            extra = f" (+{s['added_weight_lbs']} lbs)" if "added_weight_lbs" in s else ""
                            txt = f"Set {s['set_num']}: {s['reps']} reps bodyweight{extra} (RPE {s.get('rpe', '—')})"
                        if s.get("note"):
                            txt += f" — _{s['note']}_"
                        set_strings.append(f"- {txt}")
                    st.markdown("\n".join(set_strings))

                if "cardio_finisher" in log:
                    cf = log["cardio_finisher"]
                    details = ", ".join(
                        f"{k.replace('_', ' ').title()}: {v}"
                        for k, v in cf.items()
                        if k != "type"
                    )
                    st.success(f"**Cardio Finisher — {cf['type']}:** {details}")