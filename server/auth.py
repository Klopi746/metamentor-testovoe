import hashlib
import hmac
import os
import re
import secrets
import smtplib
import ssl
import time
from email.message import EmailMessage

import jwt
from flask import Blueprint, jsonify, request

from .storage import DATA, database

auth = Blueprint("auth", __name__, url_prefix="/api/auth")
PRODUCTION = os.getenv("STUDIO_ENV") == "production"
ACCESS_SECONDS = 15 * 60
REFRESH_SECONDS = 7 * 86400


def secret_key():
    value = os.getenv("STUDIO_SECRET", "")
    if len(value) >= 32:
        return value
    if PRODUCTION:
        raise RuntimeError("Production requires a random STUDIO_SECRET of at least 32 characters.")
    path = DATA / "local.key"
    if not path.exists():
        try:
            with path.open("x") as f:
                f.write(secrets.token_hex(32))
        except FileExistsError:
            pass
    return path.read_text().strip()


KEY = secret_key()


def digest(value):
    return hmac.new(KEY.encode(), value.encode(), hashlib.sha256).hexdigest()


def deliver(email, code):
    message = EmailMessage()
    message["From"] = os.getenv("SMTP_FROM", "studio@local.test")
    message["To"] = email
    message["Subject"] = "Код входа в Playkit"
    message.set_content(f"Код входа: {code}\n\nОн действует 10 минут и подходит для одного входа.")
    mode = os.getenv("SMTP_SECURITY", "plain").lower()
    if mode not in {"plain", "ssl", "starttls"} or (PRODUCTION and mode == "plain"):
        raise ValueError("Configure TLS for the SMTP provider.")
    host = os.getenv("SMTP_HOST", "mail")
    port = int(os.getenv("SMTP_PORT", "1025"))
    context = ssl.create_default_context()
    conn = smtplib.SMTP_SSL(host, port, timeout=12, context=context) if mode == "ssl" else smtplib.SMTP(host, port, timeout=12)
    with conn:
        if mode == "starttls":
            conn.starttls(context=context)
        if os.getenv("SMTP_USERNAME"):
            conn.login(os.environ["SMTP_USERNAME"], os.environ["SMTP_PASSWORD"])
        conn.send_message(message)


def fields():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def email_value(data):
    value = data.get("email", "")
    if not isinstance(value, str):
        return ""
    value = value.strip().lower()
    return value if len(value) <= 254 and re.fullmatch(r"[^\s@<>(),;:]+@[^\s@<>(),;:]+\.[^\s@<>(),;:]+", value) else ""


def current_user():
    token = request.cookies.get("studio_access")
    if request.headers.get("Authorization", "").startswith("Bearer "):
        token = request.headers["Authorization"][7:]
    if not token:
        return None
    try:
        claims = jwt.decode(token, KEY, algorithms=["HS256"], audience="studio", issuer="studio",
                            options={"require": ["exp", "iat", "sub", "sid"]})
        with database() as db:
            return db.execute("""SELECT u.id,u.email FROM sessions s JOIN users u ON u.id=s.user_id
                WHERE s.id=? AND u.id=? AND s.expires>?""", (claims["sid"], claims["sub"], int(time.time()))).fetchone()
    except jwt.InvalidTokenError:
        return None


def tokens(user, session, refresh, now):
    access = jwt.encode({"sub": str(user["id"]), "sid": session, "iat": now, "exp": now + ACCESS_SECONDS,
                         "aud": "studio", "iss": "studio"}, KEY, algorithm="HS256")
    res = jsonify(email=user["email"], access_token=access, token_type="Bearer", expires_in=ACCESS_SECONDS)
    attrs = dict(httponly=True, secure=PRODUCTION, samesite="None" if PRODUCTION else "Lax", partitioned=PRODUCTION)
    res.set_cookie("studio_access", access, max_age=ACCESS_SECONDS, path="/", **attrs)
    res.set_cookie("studio_refresh", refresh, max_age=REFRESH_SECONDS, path="/api/auth", **attrs)
    return res


@auth.post("/code")
def send_code():
    email = email_value(fields())
    if not email:
        return jsonify(error="Введите действующий email."), 400
    now = int(time.time())
    address = request.remote_addr or ""
    code = f"{secrets.randbelow(1000000):06d}"
    signature = digest(email + ":" + code)
    with database(True) as db:
        db.execute("DELETE FROM sends WHERE at<=?", (now - 3600,))
        db.execute("DELETE FROM codes WHERE expires<=?", (now,))
        db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
        count, first, recent = db.execute("SELECT COUNT(*),MIN(at),MAX(at) FROM sends WHERE email=?", (email,)).fetchone()
        network, network_first = db.execute("SELECT COUNT(*),MIN(at) FROM sends WHERE address=?", (address,)).fetchone()
        available = max((recent or 0) + 60, first + 3600 if count >= 5 else 0,
                        network_first + 3600 if network >= 30 else 0)
        if available > now:
            return jsonify(error="Пока действует лимит отправки писем."), 429, {"Retry-After": str(available - now)}
        db.execute("INSERT INTO sends VALUES (?,?,?)", (email, address, now))
        db.execute("INSERT OR REPLACE INTO codes VALUES (?,?,?,0)", (email, signature, now + 600))
    try:
        deliver(email, code)
    except (OSError, smtplib.SMTPException, ValueError, KeyError):
        with database(True) as db:
            db.execute("DELETE FROM codes WHERE email=? AND digest=?", (email, signature))
        return jsonify(error="Почтовый сервер не принял письмо. Попробуйте позже."), 503
    return jsonify(sent=True), 202


@auth.post("/verify")
def verify():
    data = fields()
    email, code, now = email_value(data), data.get("code"), int(time.time())
    if not email or not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code):
        return jsonify(error="Введите шесть цифр из письма."), 400
    with database(True) as db:
        row = db.execute("SELECT * FROM codes WHERE email=?", (email,)).fetchone()
        if not row or row["expires"] <= now or row["attempts"] >= 5:
            return jsonify(error="Код недействителен. Запросите новый."), 401
        if not hmac.compare_digest(row["digest"], digest(email + ":" + code)):
            db.execute("UPDATE codes SET attempts=attempts+1 WHERE email=?", (email,))
            return jsonify(error="Неверный код."), 401
        db.execute("DELETE FROM codes WHERE email=?", (email,))
        db.execute("INSERT OR IGNORE INTO users(email) VALUES (?)", (email,))
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        session, refresh = secrets.token_urlsafe(18), secrets.token_urlsafe(40)
        db.execute("INSERT INTO sessions VALUES (?,?,?,?)", (session, user["id"], digest(refresh), now + REFRESH_SECONDS))
    return tokens(user, session, refresh, now)


@auth.post("/refresh")
def renew():
    now = int(time.time())
    old = digest(request.cookies.get("studio_refresh", ""))
    with database(True) as db:
        row = db.execute("SELECT * FROM sessions WHERE digest=? AND expires>?", (old, now)).fetchone()
        if not row:
            return jsonify(error="Войдите по почте."), 401
        refresh = secrets.token_urlsafe(40)
        db.execute("UPDATE sessions SET digest=?,expires=? WHERE id=?", (digest(refresh), now + REFRESH_SECONDS, row["id"]))
        user = db.execute("SELECT * FROM users WHERE id=?", (row["user_id"],)).fetchone()
    return tokens(user, row["id"], refresh, now)


@auth.post("/logout")
def logout():
    with database(True) as db:
        db.execute("DELETE FROM sessions WHERE digest=?", (digest(request.cookies.get("studio_refresh", "")),))
    res = jsonify(signed_out=True)
    for name, path in [("studio_access", "/"), ("studio_refresh", "/api/auth")]:
        res.delete_cookie(name, path=path, secure=PRODUCTION, httponly=True,
                          samesite="None" if PRODUCTION else "Lax", partitioned=PRODUCTION)
    return res
