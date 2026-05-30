import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paper_carving.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nickname TEXT NOT NULL,
            age_group TEXT NOT NULL CHECK(age_group IN ('儿童','青少年','成人')),
            technique TEXT NOT NULL CHECK(technique IN ('浮雕','镂空','立体','综合'))
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            course_date TEXT NOT NULL,
            topic TEXT NOT NULL,
            duration_hours REAL NOT NULL,
            evaluation TEXT NOT NULL CHECK(evaluation IN ('优秀','良好','一般','需改进')),
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS artworks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            completed_date TEXT NOT NULL,
            technique TEXT NOT NULL,
            competition TEXT NOT NULL DEFAULT '未参赛' CHECK(competition IN ('未参赛','获奖','未获奖')),
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
    """)
    conn.commit()
    conn.close()


def query(sql, params=(), one=False):
    conn = get_conn()
    try:
        cur = conn.execute(sql, params)
        if one:
            row = cur.fetchone()
            return dict(row) if row else None
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def execute(sql, params=()):
    conn = get_conn()
    try:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_students():
    return query("SELECT * FROM students ORDER BY id DESC")


def add_student(nickname, age_group, technique):
    return execute(
        "INSERT INTO students (nickname, age_group, technique) VALUES (?, ?, ?)",
        (nickname, age_group, technique),
    )


def delete_student(sid):
    return execute("DELETE FROM students WHERE id = ?", (sid,))


def get_courses():
    return query(
        """SELECT c.*, s.nickname AS student_name
           FROM courses c JOIN students s ON c.student_id = s.id
           ORDER BY c.course_date DESC"""
    )


def add_course(student_id, course_date, topic, duration_hours, evaluation):
    return execute(
        "INSERT INTO courses (student_id, course_date, topic, duration_hours, evaluation) VALUES (?, ?, ?, ?, ?)",
        (student_id, course_date, topic, duration_hours, evaluation),
    )


def delete_course(cid):
    return execute("DELETE FROM courses WHERE id = ?", (cid,))


def get_artworks():
    return query(
        """SELECT a.*, s.nickname AS student_name
           FROM artworks a JOIN students s ON a.student_id = s.id
           ORDER BY a.completed_date DESC"""
    )


def add_artwork(student_id, title, completed_date, technique, competition):
    return execute(
        "INSERT INTO artworks (student_id, title, completed_date, technique, competition) VALUES (?, ?, ?, ?, ?)",
        (student_id, title, completed_date, technique, competition),
    )


def delete_artwork(aid):
    return execute("DELETE FROM artworks WHERE id = ?", (aid,))


def top5_this_month():
    return query(
        """SELECT s.nickname, s.technique, COUNT(*) AS cnt
           FROM artworks a JOIN students s ON a.student_id = s.id
           WHERE strftime('%Y-%m', a.completed_date) = strftime('%Y-%m', 'now')
           GROUP BY a.student_id
           ORDER BY cnt DESC
           LIMIT 5"""
    )


def avg_hours_by_technique(technique):
    result = query(
        """SELECT ROUND(AVG(c.duration_hours), 1) AS avg_hours, COUNT(*) AS cnt
           FROM courses c JOIN students s ON c.student_id = s.id
           WHERE s.technique = ?""",
        (technique,),
        one=True,
    )
    if not result or result["cnt"] == 0:
        return None
    return result["avg_hours"]
