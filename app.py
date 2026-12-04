
from flask import Flask, render_template, request, redirect, url_for
import sqlite3
import calendar
from datetime import datetime, date, timedelta
from pathlib import Path

app = Flask(__name__)

DATABASE = Path(__file__).with_name("studyflow.db")


# Connect to the database
def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


# Create the database tables
def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS exams (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                exam_date TEXT NOT NULL,
                exam_time TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                notes TEXT
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                completed INTEGER DEFAULT 0
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS grades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                score REAL NOT NULL
            )
        """)


# Main dashboard
@app.route("/")
def index():
    now = datetime.now()
    today = date.today()

    with get_db() as db:
        rows = db.execute("""
            SELECT * FROM exams
            ORDER BY exam_date, exam_time
        """).fetchall()

        tasks = db.execute(
            "SELECT * FROM tasks ORDER BY completed, id"
        ).fetchall()

        grades = db.execute(
            "SELECT * FROM grades"
        ).fetchall()

    exams = []
    reminders = []

    for row in rows:
        exam = dict(row)

        exam_datetime = datetime.fromisoformat(
            exam["exam_date"] + "T" + exam["exam_time"]
        )

        remaining = exam_datetime - now

        exam["days_left"] = (
            exam_datetime.date() - today
        ).days

        exam["upcoming"] = remaining.total_seconds() >= 0

        exams.append(exam)

        # Generate reminders for upcoming exams
        if exam["upcoming"]:
            if remaining <= timedelta(hours=24):
                reminders.append(
                    f'{exam["subject"]} is within 24 hours!'
                )
            elif remaining <= timedelta(days=7):
                reminders.append(
                    f'{exam["subject"]} is coming this week.'
                )

    upcoming = [e for e in exams if e["upcoming"]]

    completed_tasks = sum(
        task["completed"] for task in tasks
    )

    progress = round(
        completed_tasks / len(tasks) * 100
    ) if tasks else 0

    average = round(
        sum(g["score"] for g in grades) / len(grades), 1
    ) if grades else 0

    # Calendar navigation
    year = request.args.get(
        "year", today.year, type=int
    )

    month = request.args.get(
        "month", today.month, type=int
    )

    if not 1 <= month <= 12 or not 1900 <= year <= 9998:
        year, month = today.year, today.month

    weeks = calendar.monthcalendar(year, month)

    month_name = calendar.month_name[month]

    previous = date(year, month, 1) - timedelta(days=1)

    next_month = (
        date(year, month, 28) + timedelta(days=4)
    ).replace(day=1)

    exam_days = {}

    for exam in exams:
        exam_days.setdefault(
            exam["exam_date"], []
        ).append(exam["subject"])

    return render_template(
        "index.html",
        exams=exams,
        upcoming=upcoming,
        reminders=reminders,
        tasks=tasks,
        grades=grades,
        average=average,
        progress=progress,
        completed_tasks=completed_tasks,
        today=today,
        weeks=weeks,
        month=month,
        year=year,
        month_name=month_name,
        previous=previous,
        next_month=next_month,
        exam_days=exam_days
    )


# Add a new exam
@app.route("/add-exam", methods=["POST"])
def add_exam():
    subject = request.form["subject"].strip()
    exam_date = request.form["exam_date"]
    exam_time = request.form["exam_time"]
    difficulty = request.form["difficulty"]
    notes = request.form.get("notes", "")

    try:
        datetime.fromisoformat(
            exam_date + "T" + exam_time
        )
    except ValueError:
        return "Invalid exam date or time", 400

    if not subject or difficulty not in (
        "Easy", "Medium", "Hard"
    ):
        return "Invalid exam details", 400

    with get_db() as db:
        db.execute("""
            INSERT INTO exams
            (subject, exam_date, exam_time, difficulty, notes)
            VALUES (?, ?, ?, ?, ?)
        """, (
            subject, exam_date, exam_time,
            difficulty, notes
        ))

    return redirect(url_for("index"))


# Delete an exam
@app.route("/delete-exam/<int:exam_id>", methods=["POST"])
def delete_exam(exam_id):
    with get_db() as db:
        db.execute(
            "DELETE FROM exams WHERE id = ?",
            (exam_id,)
        )

    return redirect(url_for("index"))


# Add a study task
@app.route("/add-task", methods=["POST"])
def add_task():
    title = request.form["title"].strip()

    if title:
        with get_db() as db:
            db.execute(
                "INSERT INTO tasks (title) VALUES (?)",
                (title,)
            )

    return redirect(url_for("index") + "#tasks")


# Mark a task as completed or incomplete
@app.route("/toggle-task/<int:task_id>", methods=["POST"])
def toggle_task(task_id):
    with get_db() as db:
        db.execute("""
            UPDATE tasks
            SET completed = 1 - completed
            WHERE id = ?
        """, (task_id,))

    return redirect(url_for("index") + "#tasks")


# Delete a study task
@app.route("/delete-task/<int:task_id>", methods=["POST"])
def delete_task(task_id):
    with get_db() as db:
        db.execute(
            "DELETE FROM tasks WHERE id = ?",
            (task_id,)
        )

    return redirect(url_for("index") + "#tasks")


# Add an exam grade
@app.route("/add-grade", methods=["POST"])
def add_grade():
    subject = request.form["subject"].strip()

    try:
        score = float(request.form["score"])
    except ValueError:
        return "Invalid grade", 400

    if subject and 0 <= score <= 100:
        with get_db() as db:
            db.execute("""
                INSERT INTO grades (subject, score)
                VALUES (?, ?)
            """, (subject, score))

    return redirect(url_for("index") + "#grades")


# Delete a grade
@app.route("/delete-grade/<int:grade_id>", methods=["POST"])
def delete_grade(grade_id):
    with get_db() as db:
        db.execute(
            "DELETE FROM grades WHERE id = ?",
            (grade_id,)
        )

    return redirect(url_for("index") + "#grades")


# Start the application
if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=80, debug=True)
