import os
import sqlite3
import json
import secrets
from functools import wraps
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, jsonify, flash
)
from werkzeug.security import generate_password_hash, check_password_hash




def load_env():
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")

    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as file:
            for line in file:
                line = line.strip()

                if not line or line.startswith("#") or "=" not in line:
                    continue

                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY") or secrets.token_hex(32)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "sumit_ai.db")




def db():
    connection = sqlite3.connect(DB_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    return connection




def init_db():

    with db() as con:

        con.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS chats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL DEFAULT 'New Chat',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        
        chat_columns = {
            row["name"]
            for row in con.execute("PRAGMA table_info(chats)")
        }

        if "title" not in chat_columns:
            con.execute(
                "ALTER TABLE chats ADD COLUMN title TEXT DEFAULT 'New Chat'"
            )

        if "created_at" not in chat_columns:
            con.execute(
                "ALTER TABLE chats ADD COLUMN created_at TIMESTAMP"
            )

        message_columns = {
            row["name"]
            for row in con.execute("PRAGMA table_info(messages)")
        }

        if "created_at" not in message_columns:
            con.execute(
                "ALTER TABLE messages ADD COLUMN created_at TIMESTAMP"
            )

        con.execute("""
            CREATE INDEX IF NOT EXISTS idx_chats_user
            ON chats(user_id)
        """)

        con.execute("""
            CREATE INDEX IF NOT EXISTS idx_messages_chat
            ON messages(chat_id)
        """)

    print("DATABASE INITIALIZED:", DB_PATH)


init_db()



def login_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper




@app.route("/")
def home():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))



@app.route("/register", methods=["GET", "POST"])
def register():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not username or not email or not password:
            flash("Please fill all fields.", "error")
            return redirect(url_for("register"))

        if len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
            return redirect(url_for("register"))

        hashed_password = generate_password_hash(password)

        try:
            with db() as con:
                con.execute("""
                    INSERT INTO users(username, email, password)
                    VALUES (?, ?, ?)
                """, (username, email, hashed_password))

            flash("Registration successful. Please login.", "success")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("Username or email already exists.", "error")
            return redirect(url_for("register"))

        except sqlite3.Error as error:
            print("REGISTER DATABASE ERROR:", error)
            flash("Registration failed. Please try again.", "error")
            return redirect(url_for("register"))

    return render_template("register.html")



@app.route("/login", methods=["GET", "POST"])
def login():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Enter username/email and password.", "error")
            return redirect(url_for("login"))

        try:
            with db() as con:
                user = con.execute("""
                    SELECT * FROM users
                    WHERE username = ? OR email = ?
                """, (username, username.lower())).fetchone()

            if user and check_password_hash(user["password"], password):

                session.clear()
                session["user_id"] = user["id"]
                session["username"] = user["username"]

                return redirect(url_for("dashboard"))

            flash("Invalid username/email or password.", "error")
            return redirect(url_for("login"))

        except sqlite3.Error as error:
            print("LOGIN DATABASE ERROR:", error)
            flash("Login database error. Please try again.", "error")
            return redirect(url_for("login"))

    return render_template("login.html")



@app.route("/logout")
def logout():

    session.clear()
    return redirect(url_for("login"))



@app.route("/dashboard")
@login_required
def dashboard():

    with db() as con:
        chats = con.execute("""
            SELECT * FROM chats
            WHERE user_id = ?
            ORDER BY id DESC
        """, (session["user_id"],)).fetchall()

    return render_template(
        "dashboard.html",
        chats=chats,
        username=session.get("username")
    )




@app.route("/new-chat", methods=["POST"])
@login_required
def new_chat():

    with db() as con:
        cursor = con.execute("""
            INSERT INTO chats(user_id, title)
            VALUES (?, ?)
        """, (session["user_id"], "New Chat"))

        chat_id = cursor.lastrowid

    return jsonify({"chat_id": chat_id})




@app.route("/chat/<int:chat_id>")
@login_required
def open_chat(chat_id):

    with db() as con:

        chat = con.execute("""
            SELECT * FROM chats
            WHERE id = ? AND user_id = ?
        """, (chat_id, session["user_id"])).fetchone()

        if not chat:
            flash("Chat not found.", "error")
            return redirect(url_for("dashboard"))

        messages = con.execute("""
            SELECT * FROM messages
            WHERE chat_id = ?
            ORDER BY id ASC
        """, (chat_id,)).fetchall()

        chats = con.execute("""
            SELECT * FROM chats
            WHERE user_id = ?
            ORDER BY id DESC
        """, (session["user_id"],)).fetchall()

    return render_template(
        "dashboard.html",
        chats=chats,
        username=session.get("username"),
        active_chat=chat,
        messages=messages
    )



def get_ai_reply(history):

    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    if not api_key:
        return "Gemini API key missing. Please check Render Environment Variables."

    url = (
        "https://generativelanguage.googleapis.com/v1beta/"
        f"models/{model}:generateContent"
    )

    contents = []

    for message in history:

        role = message.get("role")

        if role == "assistant":
            role = "model"

        if role not in ("user", "model"):
            continue

        contents.append({
            "role": role,
            "parts": [{"text": message.get("content", "")}]
        })

    payload = {
        "systemInstruction": {
            "parts": [{
                "text": (
                    "You are Sumit AI, a helpful personal AI assistant. "
                    "Answer clearly and accurately. Use simple language "
                    "and Hinglish when appropriate."
                )
            }]
        },
        "contents": contents
    }

    try:

        req = Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key
            },
            method="POST"
        )

        with urlopen(req, timeout=60) as response:
            result = json.loads(response.read().decode("utf-8"))

        return result["candidates"][0]["content"]["parts"][0]["text"]

    except HTTPError as error:

        error_text = error.read().decode("utf-8", "replace")
        print("GEMINI API ERROR:", error.code, error_text)

        return "AI service error. Please check your Gemini API configuration."

    except (URLError, TimeoutError) as error:

        print("GEMINI CONNECTION ERROR:", error)
        return "Unable to connect to AI service. Please try again."

    except (KeyError, IndexError, ValueError) as error:

        print("GEMINI RESPONSE ERROR:", error)
        return "AI returned an unexpected response. Please try again."




@app.route("/api/chat", methods=["POST"])
@login_required
def api_chat():

    data = request.get_json(silent=True) or {}

    message = data.get("message", "")
    chat_id = data.get("chat_id")

    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Please enter a message."}), 400

    try:
        chat_id = int(chat_id)
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid chat ID."}), 400

    message = message.strip()

    with db() as con:

        chat = con.execute("""
            SELECT * FROM chats
            WHERE id = ? AND user_id = ?
        """, (chat_id, session["user_id"])).fetchone()

        if not chat:
            return jsonify({"error": "Chat not found."}), 404

        count = con.execute("""
            SELECT COUNT(*) FROM messages
            WHERE chat_id = ?
        """, (chat_id,)).fetchone()[0]

        if count == 0:

            title = message[:40]

            con.execute("""
                UPDATE chats SET title = ?
                WHERE id = ?
            """, (title, chat_id))

        con.execute("""
            INSERT INTO messages(chat_id, role, content)
            VALUES (?, ?, ?)
        """, (chat_id, "user", message))

        rows = con.execute("""
            SELECT role, content FROM messages
            WHERE chat_id = ?
            ORDER BY id DESC LIMIT 16
        """, (chat_id,)).fetchall()

        history = [
            {
                "role": row["role"],
                "content": row["content"]
            }
            for row in reversed(rows)
        ]

    answer = get_ai_reply(history)

    with db() as con:
        con.execute("""
            INSERT INTO messages(chat_id, role, content)
            VALUES (?, ?, ?)
        """, (chat_id, "assistant", answer))

    return jsonify({"reply": answer})




@app.route("/delete-chat/<int:chat_id>", methods=["POST"])
@login_required
def delete_chat(chat_id):

    with db() as con:

        chat = con.execute("""
            SELECT id FROM chats
            WHERE id = ? AND user_id = ?
        """, (chat_id, session["user_id"])).fetchone()

        if chat:

            con.execute("""
                DELETE FROM messages WHERE chat_id = ?
            """, (chat_id,))

            con.execute("""
                DELETE FROM chats
                WHERE id = ? AND user_id = ?
            """, (chat_id, session["user_id"]))

    return redirect(url_for("dashboard"))



if __name__ == "__main__":
    app.run(debug=True)
