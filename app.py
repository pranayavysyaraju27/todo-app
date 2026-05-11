"""
Zenith — Premium Flask To-Do & Productivity App
Run:
    pip install -r requirements.txt
    python app.py
Then open http://127.0.0.1:5000
"""
import os
from datetime import datetime, date, timedelta
from flask import (
    Flask, render_template, request, redirect, url_for,
    jsonify, flash, abort
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user, logout_user,
    login_required, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
from urllib.parse import urlparse
from sqlalchemy import func

# ---------- App setup ----------
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)

app = Flask(__name__, instance_path=INSTANCE_DIR)
app.config["SECRET_KEY"] = "change-me-in-prod"
app.config["SQLALCHEMY_DATABASE_URI"] = (
    "sqlite:///" + os.path.join(INSTANCE_DIR, "database.db")
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to continue."
login_manager.login_message_category = "warning"


@login_manager.unauthorized_handler
def unauthorized():
    if request.path.startswith("/api/"):
        return jsonify({"error": "Authentication required"}), 401
    return redirect(url_for("login", next=request.path))


# ---------- Models ----------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    tasks = db.relationship("Task", backref="user", cascade="all, delete-orphan", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    priority = db.Column(db.String(10), default="medium")  # high|medium|low
    category = db.Column(db.String(60), default="General")
    due_date = db.Column(db.Date, nullable=True)
    due_time = db.Column(db.String(10), nullable=True)
    important = db.Column(db.Boolean, default=False)
    recurring = db.Column(db.String(20), default="none")  # none|daily|weekly|monthly
    completed = db.Column(db.Boolean, default=False)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    sort_order = db.Column(db.Integer, default=0)
    subtasks = db.relationship(
        "Subtask", backref="task", cascade="all, delete-orphan", lazy=True
    )

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description or "",
            "priority": self.priority,
            "category": self.category,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "due_time": self.due_time,
            "important": self.important,
            "recurring": self.recurring,
            "completed": self.completed,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "created_at": self.created_at.isoformat(),
            "sort_order": self.sort_order,
            "subtasks": [s.to_dict() for s in self.subtasks],
        }


class Subtask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("task.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    completed = db.Column(db.Boolean, default=False)

    def to_dict(self):
        return {"id": self.id, "title": self.title, "completed": self.completed}


with app.app_context():
    db.create_all()


# ---------- Helpers ----------
def parse_date(s):
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None


def task_from_form(data, task=None):
    task = task or Task()
    task.title = (data.get("title") or "").strip()
    task.description = (data.get("description") or "").strip()
    task.priority = data.get("priority", "medium")
    task.category = (data.get("category") or "General").strip() or "General"
    task.due_date = parse_date(data.get("due_date"))
    task.due_time = data.get("due_time") or None
    task.important = bool(data.get("important"))
    task.recurring = data.get("recurring", "none")
    return task


def task_query():
    return Task.query.filter_by(user_id=current_user.id)


def get_task_or_404(task_id):
    return task_query().filter_by(id=task_id).first_or_404()


def get_subtask_or_404(sid):
    subtask = Subtask.query.get_or_404(sid)
    if subtask.task.user_id != current_user.id:
        abort(404)
    return subtask


# ---------- Authentication routes ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if not username or not email or not password:
            flash("Username, email, and password are required.", "danger")
            return redirect(url_for("register"))
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("register"))
        if User.query.filter_by(username=username).first():
            flash("Username already taken.", "danger")
            return redirect(url_for("register"))
        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "danger")
            return redirect(url_for("register"))

        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        login_user(user)
        flash("Registration successful. Welcome!", "success")
        next_page = request.args.get("next")
        if not next_page or url_parse(next_page).netloc != "":
            next_page = url_for("dashboard")
        return redirect(next_page)

    return render_template("register.html", page="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        user = User.query.filter_by(email=email).first()
        if user is None or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return redirect(url_for("login"))

        login_user(user)
        flash("Logged in successfully.", "success")
        next_page = request.args.get("next")
        if not next_page or url_parse(next_page).netloc != "":
            next_page = url_for("dashboard")
        return redirect(next_page)

    return render_template("login.html", page="login")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# ---------- Page routes ----------
@app.route("/")
@login_required
def dashboard():
    today = date.today()
    total = task_query().count()
    completed = task_query().filter_by(completed=True).count()
    pending = total - completed
    today_tasks = task_query().filter(Task.due_date == today, Task.completed == False).order_by(Task.sort_order).all()
    upcoming = (
        task_query().filter(Task.due_date > today, Task.completed == False)
        .order_by(Task.due_date)
        .limit(5)
        .all()
    )
    progress = int((completed / total) * 100) if total else 0
    streak = calc_streak()
    return render_template(
        "dashboard.html",
        page="dashboard",
        total=total,
        completed=completed,
        pending=pending,
        progress=progress,
        today_tasks=today_tasks,
        upcoming=upcoming,
        streak=streak,
    )


@app.route("/tasks")
@login_required
def tasks_page():
    f = request.args.get("filter", "all")
    q = request.args.get("q", "").strip()
    today = date.today()
    query = task_query()
    if f == "today":
        query = query.filter(Task.due_date == today, Task.completed == False)
    elif f == "upcoming":
        query = query.filter(Task.due_date > today, Task.completed == False)
    elif f == "completed":
        query = query.filter(Task.completed == True)
    elif f == "important":
        query = query.filter(Task.important == True)
    elif f == "pending":
        query = query.filter(Task.completed == False)
    if q:
        query = query.filter(Task.title.ilike(f"%{q}%"))
    tasks = query.order_by(Task.sort_order, Task.created_at.desc()).all()
    return render_template(
        "tasks.html", page="tasks", tasks=tasks, current_filter=f, q=q
    )


@app.route("/calendar")
@login_required
def calendar_page():
    tasks = task_query().filter(Task.due_date.isnot(None)).all()
    events = [
        {
            "id": t.id,
            "title": t.title,
            "start": t.due_date.isoformat(),
            "color": {"high": "#ef4444", "medium": "#f59e0b", "low": "#10b981"}.get(
                t.priority, "#6366f1"
            ),
        }
        for t in tasks
    ]
    return render_template("calendar.html", page="calendar", events=events)


@app.route("/analytics")
@login_required
def analytics_page():
    today = date.today()
    days = [(today - timedelta(days=i)) for i in range(6, -1, -1)]
    labels = [d.strftime("%a") for d in days]
    completed_counts = []
    created_counts = []
    for d in days:
        completed_counts.append(
            task_query()
            .filter(func.date(Task.completed_at) == d, Task.completed == True)
            .count()
        )
        created_counts.append(
            task_query().filter(func.date(Task.created_at) == d).count()
        )
    by_priority = {
        "high": task_query().filter_by(priority="high").count(),
        "medium": task_query().filter_by(priority="medium").count(),
        "low": task_query().filter_by(priority="low").count(),
    }
    total = task_query().count()
    completed = task_query().filter_by(completed=True).count()
    return render_template(
        "analytics.html",
        page="analytics",
        labels=labels,
        completed_counts=completed_counts,
        created_counts=created_counts,
        by_priority=by_priority,
        total=total,
        completed=completed,
        pending=total - completed,
        streak=calc_streak(),
    )


@app.route("/settings")
@login_required
def settings_page():
    return render_template("settings.html", page="settings")


# ---------- CRUD / API ----------
@app.route("/api/tasks", methods=["GET"])
@login_required
def api_list_tasks():
    tasks = task_query().order_by(Task.sort_order, Task.created_at.desc()).all()
    return jsonify([t.to_dict() for t in tasks])


@app.route("/api/tasks", methods=["POST"])
@login_required
def api_create_task():
    data = request.get_json() or request.form
    if not (data.get("title") or "").strip():
        return jsonify({"error": "Title required"}), 400
    task = task_from_form(data)
    task.user_id = current_user.id
    task.sort_order = (
        db.session.query(func.max(Task.sort_order))
        .filter(Task.user_id == current_user.id)
        .scalar() or 0
    ) + 1
    db.session.add(task)
    db.session.commit()
    return jsonify(task.to_dict()), 201


@app.route("/api/tasks/<int:task_id>", methods=["PUT", "PATCH"])
@login_required
def api_update_task(task_id):
    task = get_task_or_404(task_id)
    data = request.get_json() or request.form
    if "completed" in data and set(data.keys()) <= {"completed"}:
        task.completed = bool(data["completed"])
        task.completed_at = datetime.utcnow() if task.completed else None
        if task.completed and task.recurring and task.recurring != "none" and task.due_date:
            delta = {"daily": 1, "weekly": 7, "monthly": 30}.get(task.recurring, 0)
            if delta:
                clone = Task(
                    user_id=current_user.id,
                    title=task.title,
                    description=task.description,
                    priority=task.priority,
                    category=task.category,
                    due_date=task.due_date + timedelta(days=delta),
                    due_time=task.due_time,
                    important=task.important,
                    recurring=task.recurring,
                    sort_order=task.sort_order,
                )
                db.session.add(clone)
    else:
        task_from_form(data, task)
    db.session.commit()
    return jsonify(task.to_dict())


@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
@login_required
def api_delete_task(task_id):
    task = get_task_or_404(task_id)
    db.session.delete(task)
    db.session.commit()
    return jsonify({"ok": True})


@app.route("/api/tasks/reorder", methods=["POST"])
@login_required
def api_reorder():
    data = request.get_json() or {}
    order = data.get("order", [])
    for idx, tid in enumerate(order):
        t = Task.query.filter_by(id=int(tid), user_id=current_user.id).first()
        if t:
            t.sort_order = idx
    db.session.commit()
    return jsonify({"ok": True})


# Subtasks
@app.route("/api/tasks/<int:task_id>/subtasks", methods=["POST"])
@login_required
def api_add_subtask(task_id):
    task = get_task_or_404(task_id)
    data = request.get_json() or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Title required"}), 400
    s = Subtask(task_id=task.id, title=title)
    db.session.add(s)
    db.session.commit()
    return jsonify(s.to_dict()), 201


@app.route("/api/subtasks/<int:sid>", methods=["PATCH", "DELETE"])
@login_required
def api_subtask(sid):
    s = get_subtask_or_404(sid)
    if request.method == "DELETE":
        db.session.delete(s)
        db.session.commit()
        return jsonify({"ok": True})
    data = request.get_json() or {}
    if "completed" in data:
        s.completed = bool(data["completed"])
    if "title" in data:
        s.title = data["title"]
    db.session.commit()
    return jsonify(s.to_dict())


# Form-based fallback (non-AJAX) for nice flash messages
@app.route("/tasks/new", methods=["POST"])
@login_required
def form_new_task():
    if not (request.form.get("title") or "").strip():
        flash("Task title is required.", "danger")
        return redirect(request.referrer or url_for("tasks_page"))
    task = task_from_form(request.form)
    task.user_id = current_user.id
    task.sort_order = (
        db.session.query(func.max(Task.sort_order))
        .filter(Task.user_id == current_user.id)
        .scalar() or 0
    ) + 1
    db.session.add(task)
    db.session.commit()
    flash("Task added ✨", "success")
    return redirect(request.referrer or url_for("tasks_page"))


def calc_streak():
    """Consecutive days (ending today) with at least one completed task."""
    if not current_user.is_authenticated:
        return 0

    streak = 0
    d = date.today()
    while True:
        c = task_query().filter(
            func.date(Task.completed_at) == d, Task.completed == True
        ).count()
        if c == 0:
            break
        streak += 1
        d -= timedelta(days=1)
    return streak


@app.context_processor
def inject_globals():
    return {"now": datetime.now}


if __name__ == "__main__":
    app.run(debug=True)
