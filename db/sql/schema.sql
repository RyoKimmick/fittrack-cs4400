-- Create and select the FitTrack database
CREATE DATABASE IF NOT EXISTS fittrack;
USE fittrack;

-- Drop tables in reverse dependency order so this script can be re-run cleanly
DROP TABLE IF EXISTS plan_exercises;
DROP TABLE IF EXISTS workout_plans;
DROP TABLE IF EXISTS exercises;
DROP TABLE IF EXISTS muscle_groups;
DROP TABLE IF EXISTS users;

-- 1. Users (Parent table)
CREATE TABLE users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    email VARCHAR(100) NOT NULL UNIQUE,
    fitness_goal ENUM('strength', 'hypertrophy', 'endurance', 'general') NOT NULL DEFAULT 'general',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Muscle Groups (Parent table)
CREATE TABLE muscle_groups (
    muscle_group_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE,
    body_region ENUM('upper', 'lower', 'core', 'full_body') NOT NULL
);

-- 3. Exercises (Child of muscle_groups)
CREATE TABLE exercises (
    exercise_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    muscle_group_id INT NOT NULL,
    equipment VARCHAR(50) NOT NULL,
    difficulty ENUM('beginner', 'intermediate', 'advanced') NOT NULL,
    CONSTRAINT fk_exercises_muscle_group
        FOREIGN KEY (muscle_group_id)
        REFERENCES muscle_groups(muscle_group_id)
        ON DELETE RESTRICT
);

-- 4. Workout Plans (Child of users)
CREATE TABLE workout_plans (
    plan_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    plan_name VARCHAR(100) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_user_plan_name UNIQUE (user_id, plan_name),
    CONSTRAINT fk_plans_user
        FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
);

-- 5. Plan Exercises (Junction table resolving M:N between workout_plans and exercises)
CREATE TABLE plan_exercises (
    plan_exercise_id INT AUTO_INCREMENT PRIMARY KEY,
    plan_id INT NOT NULL,
    exercise_id INT NOT NULL,
    day_of_week ENUM('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun') NOT NULL,
    target_sets INT NOT NULL,
    target_reps INT NOT NULL,
    CONSTRAINT chk_target_sets CHECK (target_sets > 0),
    CONSTRAINT chk_target_reps CHECK (target_reps > 0),
    CONSTRAINT uq_plan_exercise_day UNIQUE (plan_id, exercise_id, day_of_week),
    CONSTRAINT fk_plan_exercises_plan
        FOREIGN KEY (plan_id)
        REFERENCES workout_plans(plan_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_plan_exercises_exercise
        FOREIGN KEY (exercise_id)
        REFERENCES exercises(exercise_id)
        ON DELETE RESTRICT
);