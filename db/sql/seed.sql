USE fittrack;

-- Reset tables safely so this seed script can be re-run cleanly with predictable IDs
SET FOREIGN_KEY_CHECKS = 0;
TRUNCATE TABLE plan_exercises;
TRUNCATE TABLE workout_plans;
TRUNCATE TABLE exercises;
TRUNCATE TABLE muscle_groups;
TRUNCATE TABLE users;
SET FOREIGN_KEY_CHECKS = 1;

-- 1. Users (user_id: 1 to 5)
INSERT INTO users (username, email, fitness_goal) VALUES
('alex_lifts',  'alex@fittrack.io',   'hypertrophy'),
('maya_strong', 'maya@fittrack.io',   'strength'),
('jordan_fit',  'jordan@fittrack.io', 'general'),
('sam_runs',    'sam@fittrack.io',    'endurance'),
('chris_gains', 'chris@fittrack.io',  'hypertrophy');

-- 2. Muscle Groups (muscle_group_id: 1 to 8)
INSERT INTO muscle_groups (name, body_region) VALUES
('Chest',               'upper'),
('Back',                'upper'),
('Shoulders',           'upper'),
('Arms',                'upper'),
('Quads',               'lower'),
('Hamstrings & Glutes', 'lower'),
('Core',                'core'),
('Full Body',           'full_body');

-- 3. Exercises (exercise_id: 1 to 20)
INSERT INTO exercises (name, muscle_group_id, equipment, difficulty) VALUES
-- Chest (1)
('Barbell Bench Press',    1, 'Barbell',    'intermediate'),
('Incline Dumbbell Press', 1, 'Dumbbell',   'intermediate'),
('Cable Chest Fly',        1, 'Cable',      'beginner'),
-- Back (2)
('Pull-Ups',               2, 'Bodyweight', 'intermediate'),
('Barbell Bent-Over Row',  2, 'Barbell',    'intermediate'),
('Seated Cable Row',       2, 'Cable',      'beginner'),
('Lat Pulldown',           2, 'Machine',    'beginner'),
-- Shoulders (3)
('Overhead Barbell Press', 3, 'Barbell',    'intermediate'),
('Dumbbell Lateral Raise', 3, 'Dumbbell',   'beginner'),
-- Arms (4)
('Barbell Bicep Curl',     4, 'Barbell',    'beginner'),
('Tricep Rope Pushdown',   4, 'Cable',      'beginner'),
-- Quads (5)
('Barbell Back Squat',     5, 'Barbell',    'advanced'),
('Leg Press',              5, 'Machine',    'beginner'),
('Bulgarian Split Squat',  5, 'Dumbbell',   'intermediate'),
-- Hamstrings & Glutes (6)
('Romanian Deadlift',      6, 'Barbell',    'intermediate'),
('Lying Leg Curl',         6, 'Machine',    'beginner'),
('Hip Thrust',             6, 'Barbell',    'intermediate'),
-- Core (7)
('Plank',                  7, 'Bodyweight', 'beginner'),
('Hanging Leg Raise',      7, 'Bodyweight', 'advanced'),
-- Full Body (8)
('Kettlebell Swing',       8, 'Kettlebell', 'intermediate');

-- 4. Workout Plans (plan_id: 1 to 7)
INSERT INTO workout_plans (user_id, plan_name, is_active) VALUES
(1, 'Push / Pull / Legs',          TRUE),
(1, 'Summer Cut Full Body',        FALSE),
(2, 'Powerlifting 5x5',            TRUE),
(3, 'Upper / Lower Split',         TRUE),
(4, 'Runner Strength Maintenance', TRUE),
(5, 'Hypertrophy 4-Day Split',     TRUE),
(5, 'Beginner Starter Plan',       FALSE);

-- 5. Plan Exercises (72 scheduled entries; note: Plank target_reps stores hold seconds)
INSERT INTO plan_exercises (plan_id, exercise_id, day_of_week, target_sets, target_reps) VALUES
-- Plan 1: Alex - Push / Pull / Legs (Active)
(1, 1,  'Mon', 4, 8),
(1, 2,  'Mon', 3, 10),
(1, 8,  'Mon', 3, 8),
(1, 9,  'Mon', 3, 15),
(1, 11, 'Mon', 3, 12),
(1, 4,  'Wed', 4, 8),
(1, 5,  'Wed', 4, 8),
(1, 6,  'Wed', 3, 12),
(1, 10, 'Wed', 3, 10),
(1, 12, 'Fri', 4, 6),
(1, 15, 'Fri', 3, 10),
(1, 13, 'Fri', 3, 12),
(1, 18, 'Fri', 3, 60),
(1, 1,  'Sat', 3, 10),
(1, 7,  'Sat', 3, 12),
(1, 19, 'Sat', 3, 12),

-- Plan 2: Alex - Summer Cut Full Body (Inactive)
(2, 12, 'Tue', 3, 10),
(2, 1,  'Tue', 3, 10),
(2, 20, 'Tue', 4, 15),

-- Plan 3: Maya - Powerlifting 5x5 (Active)
(3, 12, 'Mon', 5, 5),
(3, 1,  'Mon', 5, 5),
(3, 5,  'Mon', 5, 5),
(3, 12, 'Wed', 5, 5),
(3, 8,  'Wed', 5, 5),
(3, 15, 'Wed', 4, 6),
(3, 18, 'Wed', 3, 60),
(3, 12, 'Fri', 5, 5),
(3, 1,  'Fri', 5, 5),
(3, 4,  'Fri', 4, 6),
(3, 19, 'Fri', 3, 10),

-- Plan 4: Jordan - Upper / Lower Split (Active)
(4, 1,  'Mon', 3, 10),
(4, 7,  'Mon', 3, 12),
(4, 8,  'Mon', 3, 10),
(4, 10, 'Mon', 3, 12),
(4, 13, 'Tue', 3, 12),
(4, 15, 'Tue', 3, 10),
(4, 16, 'Tue', 3, 12),
(4, 18, 'Tue', 3, 45),
(4, 2,  'Thu', 3, 10),
(4, 6,  'Thu', 3, 12),
(4, 9,  'Thu', 3, 15),
(4, 11, 'Thu', 3, 12),
(4, 14, 'Fri', 3, 10),
(4, 17, 'Fri', 3, 12),
(4, 20, 'Fri', 3, 15),

-- Plan 5: Sam - Runner Strength Maintenance (Active)
(5, 14, 'Tue', 3, 10),
(5, 15, 'Tue', 3, 10),
(5, 18, 'Tue', 3, 60),
(5, 20, 'Tue', 3, 15),
(5, 12, 'Thu', 3, 8),
(5, 17, 'Thu', 3, 12),
(5, 4,  'Thu', 3, 8),
(5, 18, 'Thu', 3, 60),

-- Plan 6: Chris - Hypertrophy 4-Day Split (Active)
(6, 1,  'Mon', 4, 10),
(6, 2,  'Mon', 4, 12),
(6, 3,  'Mon', 3, 15),
(6, 11, 'Mon', 4, 12),
(6, 4,  'Tue', 4, 10),
(6, 5,  'Tue', 4, 10),
(6, 6,  'Tue', 3, 12),
(6, 10, 'Tue', 4, 12),
(6, 12, 'Thu', 4, 8),
(6, 13, 'Thu', 4, 12),
(6, 15, 'Thu', 4, 10),
(6, 16, 'Thu', 3, 12),
(6, 8,  'Fri', 4, 10),
(6, 9,  'Fri', 4, 15),
(6, 19, 'Fri', 3, 15),
(6, 18, 'Fri', 3, 60),

-- Plan 7: Chris - Beginner Starter Plan (Inactive)
(7, 1,  'Mon', 3, 12),
(7, 7,  'Mon', 3, 12),
(7, 13, 'Mon', 3, 12);