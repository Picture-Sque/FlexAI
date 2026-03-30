import sqlite3
import os
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), 'workouts.db')

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            gender TEXT,
            weight_kg REAL,
            height_cm REAL,
            fitness_goal TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS workouts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            exercise TEXT NOT NULL,
            reps INTEGER NOT NULL,
            duration_seconds REAL NOT NULL,
            avg_rep_speed REAL,
            fatigue_level INTEGER DEFAULT 0,
            form_warnings INTEGER DEFAULT 0,
            calories_burned REAL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS achievements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            icon TEXT,
            unlocked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id),
            UNIQUE(user_id, name)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
            content TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    conn.commit()
    conn.close()

def create_user(username, password_hash, gender, weight_kg, height_cm, fitness_goal):
    conn = get_connection()
    try:
        cursor = conn.execute(
            'INSERT INTO users (username, password_hash, gender, weight_kg, height_cm, fitness_goal) VALUES (?, ?, ?, ?, ?, ?)',
            (username, password_hash, gender, weight_kg, height_cm, fitness_goal)
        )
        conn.commit()
        user_id = cursor.lastrowid
    except sqlite3.IntegrityError:
        user_id = None
    finally:
        conn.close()
    return user_id

def get_user_by_username(username):
    conn = get_connection()
    user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()
    return dict(user) if user else None

def get_user_by_id(user_id):
    conn = get_connection()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
    conn.close()
    return dict(user) if user else None

def save_workout(user_id, exercise, reps, duration, avg_rep_speed=0, fatigue_level=0, form_warnings=0):
    calorie_rates = {
        'Squat': 0.6, 'Bicep Curl': 0.3, 'Jumping Jacks': 0.7,
        'Shoulder Press': 0.4, 'Lunge': 0.5, 'Push Up': 0.5,
        'High Knees': 0.8, 'Lateral Raise': 0.3
    }
    cal_rate = calorie_rates.get(exercise, 0.5)
    calories = reps * cal_rate

    conn = get_connection()
    conn.execute(
        '''INSERT INTO workouts (user_id, exercise, reps, duration_seconds, avg_rep_speed, 
           fatigue_level, form_warnings, calories_burned) VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
        (user_id, exercise, reps, duration, avg_rep_speed, fatigue_level, form_warnings, calories)
    )
    conn.commit()
    conn.close()
    check_achievements(user_id)

def get_recent_workouts(user_id, limit=10):
    conn = get_connection()
    rows = conn.execute(
        'SELECT * FROM workouts WHERE user_id = ? ORDER BY created_at DESC LIMIT ?', (user_id, limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_all_workouts(user_id):
    conn = get_connection()
    rows = conn.execute('SELECT * FROM workouts WHERE user_id = ? ORDER BY created_at DESC', (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_dashboard_stats(user_id):
    conn = get_connection()
    c = conn.cursor()

    total = c.execute('SELECT COUNT(*) FROM workouts WHERE user_id = ?', (user_id,)).fetchone()[0]
    total_reps = c.execute('SELECT COALESCE(SUM(reps), 0) FROM workouts WHERE user_id = ?', (user_id,)).fetchone()[0]
    total_calories = c.execute('SELECT COALESCE(SUM(calories_burned), 0) FROM workouts WHERE user_id = ?', (user_id,)).fetchone()[0]

    week_ago = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
    this_week = c.execute(
        'SELECT COUNT(*) FROM workouts WHERE user_id = ? AND created_at >= ?', (user_id, week_ago)
    ).fetchone()[0]

    streak = calculate_streak(c, user_id)
    conn.close()
    return {
        'total_workouts': total,
        'this_week': this_week,
        'total_reps': total_reps,
        'calories_burned': round(total_calories, 1),
        'streak': streak
    }

def calculate_streak(cursor, user_id):
    rows = cursor.execute(
        "SELECT DISTINCT DATE(created_at) as d FROM workouts WHERE user_id = ? ORDER BY d DESC", (user_id,)
    ).fetchall()
    if not rows: return 0
    streak = 0
    today = datetime.now().date()
    for row in rows:
        workout_date = datetime.strptime(row[0], '%Y-%m-%d').date()
        expected = today - timedelta(days=streak)
        if workout_date == expected:
            streak += 1
        elif workout_date == expected - timedelta(days=1):
            streak += 1
        else: break
    return streak

def get_analytics_data(user_id):
    conn = get_connection()
    c = conn.cursor()

    weekly = []
    for i in range(6, -1, -1):
        day = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
        day_label = (datetime.now() - timedelta(days=i)).strftime('%a')
        reps = c.execute(
            "SELECT COALESCE(SUM(reps), 0) FROM workouts WHERE user_id = ? AND DATE(created_at) = ?", (user_id, day)
        ).fetchone()[0]
        weekly.append({'day': day_label, 'reps': reps})

    breakdown = c.execute(
        "SELECT exercise, COUNT(*) as count, SUM(reps) as total_reps FROM workouts WHERE user_id = ? GROUP BY exercise",
        (user_id,)
    ).fetchall()
    exercise_breakdown = [{'exercise': r[0], 'count': r[1], 'total_reps': r[2]} for r in breakdown]

    records = c.execute(
        "SELECT exercise, MAX(reps) as max_reps FROM workouts WHERE user_id = ? GROUP BY exercise", (user_id,)
    ).fetchall()
    personal_records = [{'exercise': r[0], 'max_reps': r[1]} for r in records]

    monthly = []
    for i in range(29, -1, -1):
        day = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
        day_short = (datetime.now() - timedelta(days=i)).strftime('%d')
        reps = c.execute(
            "SELECT COALESCE(SUM(reps), 0) FROM workouts WHERE user_id = ? AND DATE(created_at) = ?", (user_id, day)
        ).fetchone()[0]
        monthly.append({'day': day_short, 'reps': reps})

    conn.close()
    return {
        'weekly': weekly,
        'exercise_breakdown': exercise_breakdown,
        'personal_records': personal_records,
        'monthly': monthly
    }

def get_achievements(user_id):
    conn = get_connection()
    rows = conn.execute('SELECT * FROM achievements WHERE user_id = ? ORDER BY unlocked_at DESC', (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def check_achievements(user_id):
    conn = get_connection()
    c = conn.cursor()

    total = c.execute('SELECT COUNT(*) FROM workouts WHERE user_id = ?', (user_id,)).fetchone()[0]
    total_reps = c.execute('SELECT COALESCE(SUM(reps), 0) FROM workouts WHERE user_id = ?', (user_id,)).fetchone()[0]

    milestones = [
        (1, 'First Step', 'Completed your first workout', '🏁'),
        (5, 'Getting Started', 'Completed 5 workouts', '⭐'),
        (10, 'Dedicated', 'Completed 10 workouts', '🔥'),
        (25, 'Committed', 'Completed 25 workouts', '💪'),
        (50, 'Beast Mode', 'Completed 50 workouts', '🦁'),
        (100, 'Century', 'Completed 100 workouts', '💯'),
    ]

    rep_milestones = [
        (50, 'Half Century Reps', 'Performed 50 total reps', '🎯'),
        (100, 'Rep Machine', 'Performed 100 total reps', '⚡'),
        (500, 'Rep Legend', 'Performed 500 total reps', '🏆'),
        (1000, 'Rep God', 'Performed 1000 total reps', '👑'),
    ]

    for threshold, name, desc, icon in milestones:
        if total >= threshold:
            try:
                c.execute(
                    'INSERT INTO achievements (user_id, name, description, icon) VALUES (?, ?, ?, ?)',
                    (user_id, name, desc, icon)
                )
            except sqlite3.IntegrityError:
                pass

    for threshold, name, desc, icon in rep_milestones:
        if total_reps >= threshold:
            try:
                c.execute(
                    'INSERT INTO achievements (user_id, name, description, icon) VALUES (?, ?, ?, ?)',
                    (user_id, name, desc, icon)
                )
            except sqlite3.IntegrityError:
                pass

    conn.commit()
    conn.close()

def save_chat_message(user_id, role, content):
    conn = get_connection()
    conn.execute(
        'INSERT INTO chat_messages (user_id, role, content) VALUES (?, ?, ?)',
        (user_id, role, content)
    )
    conn.commit()
    conn.close()

def get_chat_history(user_id, limit=20):
    conn = get_connection()
    rows = conn.execute(
        'SELECT * FROM (SELECT * FROM chat_messages WHERE user_id = ? ORDER BY timestamp DESC LIMIT ?) ORDER BY timestamp ASC',
        (user_id, limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def update_user_profile(user_id, weight_kg, height_cm, fitness_goal):
    conn = get_connection()
    conn.execute(
        'UPDATE users SET weight_kg = ?, height_cm = ?, fitness_goal = ? WHERE id = ?',
        (weight_kg, height_cm, fitness_goal, user_id)
    )
    conn.commit()
    conn.close()

init_db()
