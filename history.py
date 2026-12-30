import json
import secrets
import sqlite3

from pathlib import Path
from contextlib import closing
from getpass import getpass
from datetime import timedelta

from flask import Blueprint, request, render_template
from flask import redirect, url_for, session, abort

from werkzeug.security import generate_password_hash
from werkzeug.security import check_password_hash

history = Blueprint("history", __name__)

DB = Path(__file__).with_name("travel.db")


def connect():
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def init_app(app):

    with closing(connect()) as con, con:

        con.executescript("""
        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY,
            secret TEXT NOT NULL,
            password_hash TEXT,
            generated INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created TEXT DEFAULT
                (datetime('now', '+5 hours')),
            name TEXT,
            departure TEXT,
            destination TEXT,
            budget INTEGER,
            days INTEGER,
            travelers INTEGER,
            total_cost INTEGER,
            details TEXT
        );
        """)

        con.execute(
            "INSERT OR IGNORE INTO settings(id, secret) VALUES(1, ?)",
            (secrets.token_hex(32),)
        )

        app.secret_key = con.execute(
            "SELECT secret FROM settings"
        ).fetchone()[0]

    app.config.update(
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=2)
    )

    app.register_blueprint(history)


def setup_admin(reset=False):

    with closing(connect()) as con, con:

        existing = con.execute(
            "SELECT password_hash FROM settings"
        ).fetchone()[0]

        if existing and not reset:
            return

        print("Admin username: admin")

        while True:

            password = getpass("New password: ")

            if len(password) >= 8:

                confirm = getpass("Confirm password: ")

                if password == confirm:
                    break

            print("Invalid password. Try again.")

        con.execute(
            """UPDATE settings
               SET password_hash = ?,
               secret = CASE WHEN ? THEN ? ELSE secret END""",
            (generate_password_hash(password),
             reset, secrets.token_hex(32))
        )

        print("Admin password saved successfully!")


def save_plan(plan):

    with closing(connect()) as con, con:

        row = con.execute("""
        INSERT INTO plans
        (name, departure, destination, budget,
        days, travelers, total_cost, details)

        VALUES
        (:name, :departure, :destination, :budget,
        :days, :travelers, :total_cost, :details)
        """, {**plan, "details": json.dumps(plan)})

        con.execute(
            "UPDATE settings SET generated = generated + 1"
        )

        session["recent"] = (
            session.get("recent", []) + [row.lastrowid]
        )[-20:]

    return redirect(
        url_for("history.view", number=row.lastrowid),
        code=303
    )


@history.before_request
def protect():

    if request.method == "POST":

        token = session.get("csrf")

        if not token or token != request.form.get("csrf"):
            abort(400)

    if request.endpoint not in (
        "history.login", "history.view"
    ) and not session.get("admin"):

        return redirect(url_for("history.login"))


@history.after_request
def private(response):

    response.headers["Cache-Control"] = "no-store"

    return response


@history.route("/plans/<int:number>")
def view(number):

    if not session.get("admin") and number not in session.get("recent", []):
        abort(404)

    with closing(connect()) as con:

        row = con.execute(
            "SELECT details FROM plans WHERE id = ?",
            (number,)
        ).fetchone()

    if not row:
        abort(404)

    return render_template(
        "result.html",
        **json.loads(row[0])
    )


@history.route("/admin/login", methods=["GET", "POST"])
def login():

    session.setdefault("csrf", secrets.token_hex(24))

    error = None

    if request.method == "POST":

        username = request.form.get("username")
        password = request.form.get("password", "")

        with closing(connect()) as con:

            hashed = con.execute(
                "SELECT password_hash FROM settings"
            ).fetchone()[0]

        if username == "admin" and hashed and check_password_hash(hashed, password):

            session["admin"] = True
            session["csrf"] = secrets.token_hex(24)
            session.permanent = True

            return redirect(
                url_for("history.dashboard")
            )

        error = "Incorrect username or password."

    return render_template(
        "admin.html",
        login=True,
        error=error
    )


@history.route("/admin")
def dashboard():

    with closing(connect()) as con:

        total = con.execute(
            "SELECT generated FROM settings"
        ).fetchone()[0]

        rows = con.execute("""
            SELECT id, created, name, departure,
            destination, budget, days,
            travelers, total_cost
            FROM plans ORDER BY id DESC
        """).fetchall()

    return render_template(
        "admin.html",
        rows=rows,
        total=total
    )
@history.post("/admin/delete/<int:number>")
def delete(number):
    with closing(connect()) as con, con:
        con.execute(
            "DELETE FROM plans WHERE id = ?",
            (number,)
        )
    return redirect(url_for("history.dashboard"))
@history.post("/admin/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))