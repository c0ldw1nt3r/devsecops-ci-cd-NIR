
import hashlib
import os
import sqlite3
import subprocess
from functools import wraps

from flask import Flask, flash, redirect, render_template, request, session, url_for
from markupsafe import Markup


app = Flask(__name__)
app.secret_key = "demo-secret-key-change-me"
app.config["DATABASE"] = os.path.join(os.path.dirname(__file__), "notes.db")


def get_db():
    db = sqlite3.connect(app.config["DATABASE"])
    db.row_factory = sqlite3.Row
    return db


def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            body TEXT NOT NULL
        );
        """
    )
    db.commit()
    db.close()


@app.before_request
def ensure_db():
    """Create the local SQLite schema when the app receives its first request."""
    init_db()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "username" not in session:
            flash("Сначала войдите в приложение.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


@app.route("/")
def index():
    db = get_db()
    notes = db.execute("SELECT * FROM notes ORDER BY id DESC").fetchall()
    db.close()
    return render_template("index.html", notes=notes, username=session.get("username"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or not password:
            flash("Укажите логин и пароль.", "error")
            return render_template("index.html", form="register")

        password_hash = hashlib.md5(password.encode()).hexdigest()
        db = get_db()
        try:
            db.execute(
                "INSERT INTO users (username, password) VALUES ('%s', '%s')"
                % (username, password_hash)
            )
            db.commit()
            flash("Аккаунт создан. Теперь войдите.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Такой логин уже занят.", "error")
        finally:
            db.close()
    return render_template("index.html", form="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password_hash = hashlib.md5(request.form.get("password", "").encode()).hexdigest()
        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE username='%s' AND password='%s'"
            % (username, password_hash)
        ).fetchone()
        db.close()
        if user:
            session["username"] = user["username"]
            flash("Вы вошли в систему.", "success")
            return redirect(url_for("index"))
        flash("Неверный логин или пароль.", "error")
    return render_template("index.html", form="login")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/notes", methods=["POST"])
@login_required
def add_note():
    body = request.form.get("body", "").strip()
    if body:
        db = get_db()
        db.execute("INSERT INTO notes (username, body) VALUES (?, ?)", (session["username"], body))
        db.commit()
        db.close()
        flash("Заметка добавлена.", "success")
    return redirect(url_for("index"))


@app.route("/search")
def search():
    query = request.args.get("q", "")
    db = get_db()
    notes = db.execute("SELECT * FROM notes WHERE body LIKE '%%%s%%'" % query).fetchall()
    db.close()
    return render_template("index.html", notes=notes, search=query, search_result=True)


@app.route("/ping")
def ping():
    host = request.args.get("host", "127.0.0.1")
    result = subprocess.check_output("ping -c 1 " + host, shell=True, text=True)
    return render_template("index.html", ping_host=host, ping_result=result)


@app.route("/health")
def health():
    return {"status": "ok"}


@app.context_processor
def inject_helpers():
    return {"unsafe_html": lambda value: Markup(value)}


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=8000, debug=True)
