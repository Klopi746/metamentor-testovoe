import base64
import io
import json
import mimetypes
import os
import re
import secrets
import tempfile
import time
from pathlib import Path

from flask import Flask, abort, jsonify, redirect, render_template, request, send_file, send_from_directory
from PIL import Image
from werkzeug.middleware.proxy_fix import ProxyFix

from .auth import PRODUCTION, auth, current_user, digest, fields
from .bundles import BROWSER_GAME, TEMPLATE_NAMES as NAMES, browser_build_ready, write_bundle
from .storage import database, initialize

# The face detector imports an ES module. Some Windows MIME registries serve .mjs as text/plain.
mimetypes.add_type("text/javascript", ".mjs")
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024
if PRODUCTION:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
app.register_blueprint(auth)
initialize()
BUILDS = Path(os.getenv("STUDIO_BUILDS", "builds")).resolve()
COLORS = ("backgroundColor", "ballOneColor", "ballTwoColor")
RELEASE_FILE = Path(__file__).with_name("release-game.json")
RELEASE = json.loads(RELEASE_FILE.read_text(encoding="utf-8")) if RELEASE_FILE.exists() else None
AVAILABLE_TEMPLATES = (RELEASE["template"],) if RELEASE else ("trash-dash",)
if RELEASE:
    with database(True) as db:
        db.execute("INSERT OR REPLACE INTO games VALUES (?,NULL,?,?,?,0)", (RELEASE["slug"], RELEASE["template"],
                   RELEASE["title"], json.dumps(RELEASE["config"])))


@app.before_request
def check_origin():
    if request.method == "POST":
        if request.endpoint in ("campaigns", "edit_game"):
            request.max_content_length = 240 * 1024
        origin = request.headers.get("Origin")
        expected = os.getenv("PUBLIC_ORIGIN", request.host_url.rstrip("/")).rstrip("/")
        if origin and origin != expected:
            return jsonify(error="Недопустимый источник запроса."), 403
        if not request.is_json:
            return jsonify(error="Ожидается application/json."), 415


@app.after_request
def response_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    if request.path == "/":
        response.headers["Content-Security-Policy"] = "frame-ancestors 'self'"
    if not request.path.startswith("/static/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


def login_needed():
    return jsonify(error="Войдите по почте."), 401


@app.errorhandler(404)
def not_found(error):
    if request.path.startswith("/api/"):
        return jsonify(error="Игра или запрошенный ресурс не найдены."), 404
    if request.path.startswith(("/static/", "/assets/", "/engine/", "/art/")):
        return error
    return render_template("not-found.html", standalone=bool(RELEASE)), 404


def get_game(slug):
    if RELEASE and slug != RELEASE["slug"]:
        abort(404)
    with database() as db:
        row = db.execute("SELECT slug,title,template,config,created FROM games WHERE slug=?", (slug,)).fetchone()
    if not row or row["template"] not in AVAILABLE_TEMPLATES:
        abort(404)
    return {**dict(row), "config": json.loads(row["config"])}


def normalize_face(data):
    prefix = "data:image/png;base64,"
    error = "Нужна подготовленная картинка для мордочки размером 256 × 160."
    if not isinstance(data, str) or not data.startswith(prefix) or len(data) > 230_000:
        raise ValueError(error)
    try:
        raw = base64.b64decode(data[len(prefix):], validate=True)
        with Image.open(io.BytesIO(raw), formats=["PNG"]) as image:
            if image.size != (256, 160) or image.is_animated:
                raise ValueError(error)
            # Re-encode just the pixels. Never retain file metadata in a shared game.
            clean = Image.frombytes("RGBA", image.size, image.convert("RGBA").tobytes())
            output = io.BytesIO()
            clean.save(output, format="PNG")
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError(error) from exc
    return prefix + base64.b64encode(output.getvalue()).decode("ascii")


def normalize(template, value):
    if not isinstance(value, dict):
        raise ValueError("Некорректные настройки.")
    if template == "gem-hunter-match":
        level = value.get("startLevel", 0)
        if type(level) is not int or not 0 <= level <= 3:
            raise ValueError("Выберите меню или один из трёх уровней.")
        return {"startLevel": level}
    if template == "trash-dash":
        hero = value.get("character", "Trash Cat")
        if hero not in ("Trash Cat", "Rubbish Raccoon"):
            raise ValueError("Выберите персонажа из шаблона.")
        result = {"character": hero}
        if "catFace" in value and hero == "Trash Cat":
            result["catFace"] = normalize_face(value["catFace"])
        return result
    if template != "color-switch":
        raise ValueError("Этот шаблон закрыт.")
    result = {}
    for key, fallback in zip(COLORS, ("F4F4F4", "3B2F31", "FF0036")):
        color = value.get(key, fallback)
        if not isinstance(color, str) or not re.fullmatch(r"[0-9a-fA-F]{6}", color):
            raise ValueError("Введите цвет в формате RRGGBB.")
        result[key] = color.upper()
    if result["ballOneColor"] == result["ballTwoColor"]:
        raise ValueError("Для двух цветов шара нужны разные оттенки.")
    level = value.get("difficulty", 1)
    if type(level) is not int or level not in (1, 2, 3):
        raise ValueError("Допустимая сложность от 1 до 3.")
    return {**result, "platformColorFirst": result["ballOneColor"],
            "platformColorSecond": result["ballTwoColor"], "difficulty": level}


def build_files(template):
    folder = BUILDS / template / "Build"
    if not folder.is_dir() or (template == "trash-dash" and not
                               (BUILDS / template / "StreamingAssets/aa/settings.json").is_file()):
        return None
    files = {}
    for field, suffix in (("loaderUrl", ".loader.js"), ("dataUrl", ".data"),
                          ("frameworkUrl", ".framework.js"), ("codeUrl", ".wasm")):
        choices = [p for p in folder.iterdir() if p.is_file() and
                   p.name.endswith((suffix, suffix + ".br", suffix + ".gz", suffix + ".unityweb"))]
        if len(choices) != 1:
            return None
        files[field] = f"/assets/{template}/Build/{choices[0].name}"
    return files


@app.get("/health")
def health():
    with database() as db:
        db.execute("SELECT 1").fetchone()
    games = {key: (browser_build_ready(BUILDS) if key == BROWSER_GAME else bool(build_files(key)))
             for key in AVAILABLE_TEMPLATES}
    ready = all(games.values())
    return jsonify(status="ok" if ready else "missing-build", games=games), 200 if ready else 503


@app.get("/")
def studio():
    if RELEASE:
        return redirect("/play/" + RELEASE["slug"])
    return render_template("index.html")


@app.get("/art/trash-dash")
def runner_cover():
    return send_from_directory(BUILDS / "art", "trash-dash.png")


@app.get("/play/<slug>")
@app.get("/embed/<slug>")
def play(slug):
    game = get_game(slug)
    return render_template("player.html", game=game, standalone=bool(RELEASE), embedded=request.path.startswith("/embed/"))


@app.get("/api/me")
def me():
    user = current_user()
    return jsonify(email=user["email"]) if user else login_needed()


def game_revision(title, config):
    return digest(json.dumps([title, config], sort_keys=True, ensure_ascii=False))


def publication_result(slug, title, config):
    return jsonify(slug=slug, play=f"/play/{slug}", embed=f"/embed/{slug}", revision=game_revision(title, config))


@app.route("/api/games", methods=["GET", "POST"])
def campaigns():
    if RELEASE:
        abort(404)
    user = current_user()
    if not user:
        return login_needed()
    if request.method == "GET":
        with database() as db:
            rows = db.execute("SELECT slug,title,template,created FROM games WHERE owner=? ORDER BY created DESC,rowid DESC", (user["id"],)).fetchall()
        return jsonify(games=[dict(row) for row in rows])
    data = fields()
    title, template = data.get("title"), data.get("template")
    if not isinstance(title, str) or not (1 <= len(title.strip()) <= 80) or template != "trash-dash":
        return jsonify(error="Введите название и выберите открытый шаблон."), 400
    try:
        config = normalize(template, data.get("config", {}))
    except ValueError as error:
        return jsonify(error=str(error)), 400
    key = data.get("publicationKey")
    if key is not None and (not isinstance(key, str) or not re.fullmatch(r"[0-9a-f]{32}", key)):
        return jsonify(error="Обновите страницу и повторите публикацию."), 400
    suffix = digest(f"publish:{user['id']}:{key}")[:24] if key else secrets.token_urlsafe(8)
    slug = template + "-" + suffix
    with database(True) as db:
        if key:
            existing = db.execute("SELECT title,config FROM games WHERE slug=? AND owner=?", (slug, user["id"])).fetchone()
            if existing:
                if existing["title"] != title.strip() or json.loads(existing["config"]) != config:
                    version = game_revision(existing["title"], json.loads(existing["config"]))
                    return jsonify(error="Игра уже опубликована. Можно сохранить текущие правки по той же ссылке.",
                                   publication={"slug": slug, "revision": version}), 409
                return publication_result(slug, title.strip(), config)
        db.execute("INSERT INTO games VALUES (?,?,?,?,?,?)", (slug, user["id"], template, title.strip(),
                   json.dumps(config, ensure_ascii=False), int(time.time())))
    return publication_result(slug, title.strip(), config), 201


@app.route("/api/games/<slug>/edit", methods=["GET", "POST"])
def edit_game(slug):
    if RELEASE:
        abort(404)
    user = current_user()
    if not user:
        return login_needed()
    writing = request.method == "POST"
    with database(writing) as db:
        row = db.execute("SELECT title,template,config FROM games WHERE slug=? AND owner=?", (slug, user["id"])).fetchone()
        if not row or row["template"] != "trash-dash":
            return jsonify(error="Эта игра недоступна для редактирования."), 404
        previous = json.loads(row["config"])
        revision = game_revision(row["title"], previous)
        if not writing:
            return jsonify(slug=slug, title=row["title"], template=row["template"], config=previous, revision=revision)
        data = fields()
        title = data.get("title")
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 80 or "config" not in data:
            return jsonify(error="Проверь название и настройки игры."), 400
        title = title.strip()
        try:
            config = normalize(row["template"], data["config"])
        except ValueError as error:
            return jsonify(error=str(error)), 400
        # A retry after a lost response may already have applied these exact changes.
        if row["title"] != title or previous != config:
            if data.get("revision") != revision:
                return jsonify(error="В другой вкладке или на другом устройстве игру уже изменили. Открой актуальную версию."), 409
            db.execute("UPDATE games SET title=?,config=? WHERE slug=? AND owner=?",
                       (title, json.dumps(config, ensure_ascii=False), slug, user["id"]))
    return publication_result(slug, title, config)


@app.get("/api/games/<slug>")
def published(slug):
    if not current_user():
        return login_needed()
    return jsonify(get_game(slug))


@app.get("/api/games/<slug>/export")
def export_game(slug):
    if RELEASE:
        abort(404)
    user = current_user()
    if not user:
        return login_needed()
    game = get_game(slug)
    with database() as db:
        owner = db.execute("SELECT owner FROM games WHERE slug=?", (slug,)).fetchone()["owner"]
    if owner != user["id"]:
        abort(403)
    package = tempfile.SpooledTemporaryFile(max_size=2 * 1024 * 1024)
    try:
        write_bundle(package, BUILDS, game)
        size = package.tell()
        package.seek(0)
        response = send_file(package, mimetype="application/zip", as_attachment=True, download_name=slug + ".zip")
        response.content_length = size
        return response
    except FileNotFoundError:
        package.close()
        return jsonify(error="Для экспорта нужна полная Web-сборка."), 503
    except Exception:
        package.close()
        raise


@app.get("/engine/<template>")
def engine(template):
    if template not in AVAILABLE_TEMPLATES:
        abort(404)
    if not current_user():
        return login_needed()
    if template == BROWSER_GAME:
        return redirect(f"/assets/{BROWSER_GAME}/web/index.html")
    manifest = build_files(template)
    if not manifest:
        return render_template("unbuilt.html", game=NAMES[template]), 503
    manifest.update(streamingAssetsUrl=f"/assets/{template}/StreamingAssets", productName=NAMES[template],
                    companyName="MetaMentor Studio Demo", productVersion="1", matchWebGLToCanvasSize=True)
    display_title = request.args.get("title", "").strip()[:80] or NAMES[template]
    return render_template("engine.html", manifest=manifest, game=display_title)


@app.get("/assets/<template>/<path:filename>")
def game_asset(template, filename):
    if template not in AVAILABLE_TEMPLATES:
        abort(404)
    if template == BROWSER_GAME:
        if not filename.startswith("web/"):
            abort(404)
        if not current_user():
            return login_needed()
        response = send_from_directory(BUILDS / BROWSER_GAME / "web", filename[4:], conditional=True)
        response.headers["Cache-Control"] = "private, no-cache"
        return response
    if not filename.startswith(("Build/", "StreamingAssets/")):
        abort(404)
    if not current_user():
        return login_needed()
    response = send_from_directory(BUILDS / template, filename, conditional=True)
    base = filename
    for extension, encoding in ((".br", "br"), (".gz", "gzip")):
        if filename.endswith(extension):
            base = filename[:-len(extension)]
            response.headers["Content-Encoding"] = encoding
            break
    extension = Path(base).suffix
    response.headers["Content-Type"] = {".wasm": "application/wasm", ".js": "application/javascript",
                                        ".data": "application/octet-stream"}.get(extension, mimetypes.guess_type(base)[0] or "application/octet-stream")
    response.headers["Cache-Control"] = "private, no-cache"
    return response
