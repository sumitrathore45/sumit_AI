import os, sqlite3, json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
def load_dotenv():
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if not os.path.isfile(env_path):
        return False
    with open(env_path, encoding="utf-8") as env_file:
        for line in env_file:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            key, separator, value = line.partition("=")
            key = key.strip()
            if separator and key:
                value = value.strip().strip("\"'")
                os.environ[key] = value
    return True

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-secret-key-before-deployment")
DB_PATH = os.path.join(os.path.dirname(__file__), "sumit_ai.db")

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL, password TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS chats(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            title TEXT NOT NULL DEFAULT 'New chat', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        con.execute("""CREATE TABLE IF NOT EXISTS messages(
            id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL,
            role TEXT NOT NULL, content TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        init_db()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

@app.route("/")
def home():
    return redirect(url_for("dashboard") if "user_id" in session else url_for("login"))

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username=request.form.get("username","").strip()
        email=request.form.get("email","").strip().lower()
        password=request.form.get("password","")
        if len(username)<3 or len(password)<6 or "@" not in email:
            flash("Enter a username (3+ characters), valid email and password (6+ characters).","error")
            return render_template("register.html")
        try:
            with db() as con:
                cur=con.execute("INSERT INTO users(username,email,password) VALUES(?,?,?)",
                    (username,email,generate_password_hash(password)))
                session["user_id"]=cur.lastrowid
                session["username"]=username
            return redirect(url_for("dashboard"))
        except sqlite3.IntegrityError:
            flash("Username or email already exists.","error")
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        identity=request.form.get("identity","").strip()
        password=request.form.get("password","")
        with db() as con:
            user=con.execute("SELECT * FROM users WHERE username=? OR email=?",(identity,identity.lower())).fetchone()
        if user and check_password_hash(user["password"],password):
            session.clear()
            session["user_id"]=user["id"]; session["username"]=user["username"]
            return redirect(url_for("dashboard"))
        flash("Incorrect username/email or password.","error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    with db() as con:
        chats=con.execute("SELECT * FROM chats WHERE user_id=? ORDER BY id DESC",(session["user_id"],)).fetchall()
    return render_template("dashboard.html", chats=chats, username=session.get("username"))

@app.route("/new-chat", methods=["POST"])
@login_required
def new_chat():
    with db() as con:
        cur=con.execute("INSERT INTO chats(user_id,title) VALUES(?,?)",(session["user_id"],"New chat"))
        chat_id=cur.lastrowid
    return jsonify({"chat_id":chat_id})

@app.route("/chat/<int:chat_id>")
@login_required
def chat_page(chat_id):
    with db() as con:
        chat=con.execute("SELECT * FROM chats WHERE id=? AND user_id=?",(chat_id,session["user_id"])).fetchone()
        if not chat: return redirect(url_for("dashboard"))
        messages=con.execute("SELECT role,content FROM messages WHERE chat_id=? ORDER BY id",(chat_id,)).fetchall()
        chats=con.execute("SELECT * FROM chats WHERE user_id=? ORDER BY id DESC",(session["user_id"],)).fetchall()
    return render_template("dashboard.html", chats=chats, username=session.get("username"),
                           active_chat=chat, messages=messages)


def get_ai_reply(history):
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if not api_key:
        return "Gemini API key nahi mili. .env file check karo."

    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/"
        f"models/{model}:generateContent"
    )

    contents = []

    for msg in history:
        role = msg.get("role", "user")

        if role == "assistant":
            role = "model"
        elif role != "user":
            continue

        contents.append({
            "role": role,
            "parts": [{"text": msg.get("content", "")}]
        })

    if not contents:
        return "Please enter a message."

    payload = {
        "systemInstruction": {
            "parts": [{
                "text": (
                    "You are Sumit AI, a helpful personal assistant. "
                    "Explain clearly in simple language."
                )
            }]
        },
        "contents": contents
    }

    try:
        req = Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key
            },
            method="POST"
        )

        with urlopen(req, timeout=60) as response:
            data = json.loads(response.read().decode("utf-8"))

        return data["candidates"][0]["content"]["parts"][0]["text"].strip()

    except HTTPError as exc:
        error_body = exc.read().decode("utf-8", "replace")
        print("GEMINI ERROR:", exc.code, error_body)
        return f"Gemini API Error ({exc.code}): {error_body}"

    except (URLError, TimeoutError) as exc:
        print("CONNECTION ERROR:", exc)
        return f"Connection error: {exc}"

    except (KeyError, IndexError, ValueError):
        return "Gemini se unexpected response mila. Dobara try karo."

@app.route("/api/chat", methods=["POST"])
@login_required
def api_chat():
    data=request.get_json(silent=True) or {}
    message=data.get("message","").strip()
    chat_id=data.get("chat_id")
    if not message: return jsonify({"error":"Please enter a message."}),400
    with db() as con:
        chat=con.execute("SELECT * FROM chats WHERE id=? AND user_id=?",(chat_id,session["user_id"])).fetchone()
        if not chat: return jsonify({"error":"Chat not found. Start a new chat."}),404
        count=con.execute("SELECT COUNT(*) FROM messages WHERE chat_id=?",(chat_id,)).fetchone()[0]
        if count==0:
            title=message[:38]+("..." if len(message)>38 else "")
            con.execute("UPDATE chats SET title=? WHERE id=?",(title,chat_id))
        con.execute("INSERT INTO messages(chat_id,role,content) VALUES(?,?,?)",(chat_id,"user",message))
        rows=con.execute("SELECT role,content FROM messages WHERE chat_id=? ORDER BY id DESC LIMIT 16",(chat_id,)).fetchall()
        history=[{"role":r["role"],"content":r["content"]} for r in reversed(rows)]
    answer=get_ai_reply(history)
    with db() as con:
        con.execute("INSERT INTO messages(chat_id,role,content) VALUES(?,?,?)",(chat_id,"assistant",answer))
    return jsonify({"reply":answer})

@app.route("/delete-chat/<int:chat_id>", methods=["POST"])
@login_required
def delete_chat(chat_id):
    with db() as con:
        owned=con.execute("SELECT id FROM chats WHERE id=? AND user_id=?",(chat_id,session["user_id"])).fetchone()
        if owned:
            con.execute("DELETE FROM messages WHERE chat_id=?",(chat_id,))
            con.execute("DELETE FROM chats WHERE id=?",(chat_id,))
    return redirect(url_for("dashboard"))

if __name__=="__main__":
    init_db()
    app.run(debug=True)
