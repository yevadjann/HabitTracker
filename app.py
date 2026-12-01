import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from models import COLORS, Habit, HabitLog, db

load_dotenv()

APP_VERSION = os.environ.get("APP_VERSION", "1.0")

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
db.init_app(app)

# Demo habits created when the table is empty: 1 = done, oldest day first, last = today
DEMO_HABITS = [
    ("Read 20 pages", "00111111111111111111"),
    ("Drink water", "11011111011110111111"),
    ("Walk 8k steps", "10110111001011010110"),
]


def utc_today():
    return datetime.now(timezone.utc).date()


def setup_database():
    db.create_all()
    if Habit.query.count() > 0:
        return
    today = utc_today()
    for i, (name, pattern) in enumerate(DEMO_HABITS):
        habit = Habit(name=name, color=COLORS[i % len(COLORS)])
        for k, mark in enumerate(pattern):
            if mark == "1":
                habit.logs.append(HabitLog(day=today - timedelta(days=len(pattern) - 1 - k)))
        db.session.add(habit)
    db.session.commit()


def error(message, status):
    return jsonify(error=message), status


def clean_name(data):
    name = data.get("name") if isinstance(data, dict) else None
    if not isinstance(name, str):
        return None
    name = name.strip()
    return name if 1 <= len(name) <= 100 else None


@app.errorhandler(SQLAlchemyError)
def database_error(e):
    db.session.rollback()
    return error(str(e).splitlines()[0], 500)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify(status="ok", db="connected", version=APP_VERSION)
    except Exception as e:
        return jsonify(status="error", db="disconnected", version=APP_VERSION, error=str(e)), 500


@app.route("/api/habits", methods=["GET"])
def list_habits():
    habits = Habit.query.order_by(Habit.id).all()
    return jsonify([habit.to_dict() for habit in habits])


@app.route("/api/habits", methods=["POST"])
def create_habit():
    name = clean_name(request.get_json(silent=True))
    if name is None:
        return error("Name must be 1-100 characters", 400)
    habit = Habit(name=name, color=COLORS[Habit.query.count() % len(COLORS)])
    db.session.add(habit)
    db.session.commit()
    return jsonify(habit.to_dict()), 201


@app.route("/api/habits/<int:habit_id>", methods=["PATCH"])
def rename_habit(habit_id):
    habit = db.session.get(Habit, habit_id)
    if habit is None:
        return error("Habit not found", 404)
    name = clean_name(request.get_json(silent=True))
    if name is None:
        return error("Name must be 1-100 characters", 400)
    habit.name = name
    db.session.commit()
    return jsonify(habit.to_dict())


@app.route("/api/habits/<int:habit_id>", methods=["DELETE"])
def delete_habit(habit_id):
    habit = db.session.get(Habit, habit_id)
    if habit is None:
        return error("Habit not found", 404)
    db.session.delete(habit)
    db.session.commit()
    return "", 204


@app.route("/api/habits/<int:habit_id>/toggle", methods=["POST"])
def toggle_day(habit_id):
    habit = db.session.get(Habit, habit_id)
    if habit is None:
        return error("Habit not found", 404)
    data = request.get_json(silent=True)
    raw = data.get("day") if isinstance(data, dict) else None
    try:
        day = datetime.strptime(raw, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return error("Invalid date", 400)
    # The browser decides what "today" is; allow 1 day of difference for time zones
    if abs((day - utc_today()).days) > 1:
        return error("Only today can be changed", 400)

    log = HabitLog.query.filter_by(habit_id=habit.id, day=day).first()
    if log:
        db.session.delete(log)
    else:
        db.session.add(HabitLog(habit_id=habit.id, day=day))
    db.session.commit()
    return jsonify(day=day.isoformat(), done=log is None)


if __name__ == "__main__":
    with app.app_context():
        try:
            setup_database()
        except Exception as e:
            # Start anyway so /health can report the problem
            print(f"Database setup skipped: {e}")
    app.run(host="0.0.0.0", port=5000)
