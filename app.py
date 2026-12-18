from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3, os
from functools import wraps
from datetime import datetime

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")
DB = os.path.join(os.path.dirname(__file__), "project_manager.db")

def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS projects(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            owner_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(owner_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS project_members(
            project_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            PRIMARY KEY(project_id,user_id),
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS tasks(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            assigned_to INTEGER,
            status TEXT NOT NULL DEFAULT 'To Do',
            due_date TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE,
            FOREIGN KEY(assigned_to) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS comments(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS notifications(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """)

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def notify(user_id, message):
    if user_id:
        with db() as con:
            con.execute("INSERT INTO notifications(user_id,message,created_at) VALUES(?,?,?)",
                        (user_id, message, datetime.now().strftime("%Y-%m-%d %H:%M")))

def project_access(project_id):
    with db() as con:
        return con.execute("""
            SELECT p.* FROM projects p
            LEFT JOIN project_members pm ON pm.project_id=p.id
            WHERE p.id=? AND (p.owner_id=? OR pm.user_id=?)
        """, (project_id, session["user_id"], session["user_id"])).fetchone()

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("index.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        email = request.form.get("email","").strip().lower()
        password = request.form.get("password","")
        if not username or not email or len(password) < 6:
            flash("Enter all details. Password must contain at least 6 characters.", "error")
        else:
            try:
                with db() as con:
                    con.execute("INSERT INTO users(username,email,password) VALUES(?,?,?)",
                                (username,email,generate_password_hash(password)))
                flash("Account created. Please log in.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("Username or email already exists.", "error")
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        identity = request.form.get("identity","").strip()
        password = request.form.get("password","")
        with db() as con:
            user = con.execute("SELECT * FROM users WHERE username=? OR email=?", (identity,identity.lower())).fetchone()
        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("dashboard"))
        flash("Invalid login details.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    with db() as con:
        projects = con.execute("""
          SELECT DISTINCT p.*, u.username AS owner_name,
          (SELECT COUNT(*) FROM tasks t WHERE t.project_id=p.id) AS task_count
          FROM projects p JOIN users u ON u.id=p.owner_id
          LEFT JOIN project_members pm ON pm.project_id=p.id
          WHERE p.owner_id=? OR pm.user_id=? ORDER BY p.id DESC
        """, (session["user_id"],session["user_id"])).fetchall()
        unread = con.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0",
                             (session["user_id"],)).fetchone()[0]
    return render_template("dashboard.html", projects=projects, unread=unread)

@app.route("/project/create", methods=["POST"])
@login_required
def create_project():
    name = request.form.get("name","").strip()
    description = request.form.get("description","").strip()
    if not name:
        flash("Project name is required.", "error")
        return redirect(url_for("dashboard"))
    with db() as con:
        cur = con.execute("INSERT INTO projects(name,description,owner_id,created_at) VALUES(?,?,?,?)",
                          (name,description,session["user_id"],datetime.now().strftime("%Y-%m-%d")))
        pid = cur.lastrowid
        con.execute("INSERT INTO project_members(project_id,user_id) VALUES(?,?)", (pid,session["user_id"]))
    flash("Project created successfully.", "success")
    return redirect(url_for("project", project_id=pid))

@app.route("/project/<int:project_id>")
@login_required
def project(project_id):
    p = project_access(project_id)
    if not p:
        flash("Project not found or access denied.", "error")
        return redirect(url_for("dashboard"))
    with db() as con:
        members = con.execute("""
          SELECT u.id,u.username,u.email FROM users u
          JOIN project_members pm ON pm.user_id=u.id WHERE pm.project_id=? ORDER BY u.username
        """,(project_id,)).fetchall()
        tasks = con.execute("""
          SELECT t.*,u.username AS assignee FROM tasks t
          LEFT JOIN users u ON u.id=t.assigned_to
          WHERE t.project_id=? ORDER BY t.id DESC
        """,(project_id,)).fetchall()
        all_users = con.execute("SELECT id,username,email FROM users ORDER BY username").fetchall()
    return render_template("project.html", project=p, members=members, tasks=tasks, users=all_users)

@app.route("/project/<int:project_id>/member", methods=["POST"])
@login_required
def add_member(project_id):
    p = project_access(project_id)
    if not p or p["owner_id"] != session["user_id"]:
        flash("Only the project owner can add members.", "error")
        return redirect(url_for("dashboard"))
    email = request.form.get("email","").strip().lower()
    with db() as con:
        user = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not user:
            flash("No account found with that email. Ask them to register first.", "error")
        else:
            con.execute("INSERT OR IGNORE INTO project_members(project_id,user_id) VALUES(?,?)",
                        (project_id,user["id"]))
            notify(user["id"], f"You were added to project: {p['name']}")
            flash("Member added to project.", "success")
    return redirect(url_for("project", project_id=project_id))

@app.route("/project/<int:project_id>/task/create", methods=["POST"])
@login_required
def create_task(project_id):
    p = project_access(project_id)
    if not p:
        return redirect(url_for("dashboard"))
    title = request.form.get("title","").strip()
    if not title:
        flash("Task title is required.", "error")
        return redirect(url_for("project", project_id=project_id))
    assigned = request.form.get("assigned_to") or None
    due = request.form.get("due_date") or None
    with db() as con:
        cur = con.execute("""INSERT INTO tasks(project_id,title,description,assigned_to,due_date,created_at)
          VALUES(?,?,?,?,?,?)""",
          (project_id,title,request.form.get("description","").strip(),assigned,due,
           datetime.now().strftime("%Y-%m-%d %H:%M")))
        if assigned:
            notify(int(assigned), f"New task assigned: {title}")
    flash("Task created.", "success")
    return redirect(url_for("project", project_id=project_id))

@app.route("/task/<int:task_id>/status", methods=["POST"])
@login_required
def update_status(task_id):
    with db() as con:
        task = con.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not task or not project_access(task["project_id"]):
            return redirect(url_for("dashboard"))
        status = request.form.get("status")
        if status not in ["To Do","In Progress","Completed"]:
            status = "To Do"
        con.execute("UPDATE tasks SET status=? WHERE id=?", (status,task_id))
        if task["assigned_to"]:
            notify(task["assigned_to"], f"Task status updated: {task['title']} → {status}")
    return redirect(url_for("project", project_id=task["project_id"]))

@app.route("/task/<int:task_id>/comment", methods=["POST"])
@login_required
def add_comment(task_id):
    message = request.form.get("message","").strip()
    with db() as con:
        task = con.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not task or not project_access(task["project_id"]):
            return redirect(url_for("dashboard"))
        if message:
            con.execute("INSERT INTO comments(task_id,user_id,message,created_at) VALUES(?,?,?,?)",
                        (task_id,session["user_id"],message,datetime.now().strftime("%Y-%m-%d %H:%M")))
            if task["assigned_to"] and task["assigned_to"] != session["user_id"]:
                notify(task["assigned_to"], f"New comment on task: {task['title']}")
    return redirect(url_for("task_detail", task_id=task_id))

@app.route("/task/<int:task_id>")
@login_required
def task_detail(task_id):
    with db() as con:
        task = con.execute("""SELECT t.*,u.username AS assignee,p.name AS project_name
          FROM tasks t LEFT JOIN users u ON u.id=t.assigned_to
          JOIN projects p ON p.id=t.project_id WHERE t.id=?""",(task_id,)).fetchone()
        if not task or not project_access(task["project_id"]):
            return redirect(url_for("dashboard"))
        comments = con.execute("""SELECT c.*,u.username FROM comments c JOIN users u ON u.id=c.user_id
          WHERE c.task_id=? ORDER BY c.id ASC""",(task_id,)).fetchall()
    return render_template("task.html", task=task, comments=comments)

@app.route("/notifications")
@login_required
def notifications():
    with db() as con:
        items = con.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 50",
                            (session["user_id"],)).fetchall()
        con.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (session["user_id"],))
    return render_template("notifications.html", items=items)

@app.route("/api/notifications/count")
@login_required
def notification_count():
    with db() as con:
        count = con.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0",
                            (session["user_id"],)).fetchone()[0]
    return jsonify({"count": count})

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
