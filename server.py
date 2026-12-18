from flask import Flask, request, jsonify, session, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from pathlib import Path
import sqlite3
import os
import secrets
import json
import urllib.request
import urllib.error
import base64
import tempfile
import subprocess
import uuid
import re

app = Flask(__name__)

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(
    os.environ.get("MARION_DATA_DIR", str(PROJECT_DIR))
).expanduser()
DATA_DIR.mkdir(parents=True, exist_ok=True)

GENERATED_APPS_DIR = DATA_DIR / "generated_apps"
GENERATED_FILMS_DIR = DATA_DIR / "generated_films"
GENERATED_APPS_DIR.mkdir(parents=True, exist_ok=True)
GENERATED_FILMS_DIR.mkdir(parents=True, exist_ok=True)

def get_secret(env_name, filename):
    value = os.environ.get(env_name, "").strip()
    if value:
        return value
    secret_path = PROJECT_DIR / filename
    return secret_path.read_text().strip() if secret_path.is_file() else ""

secret_file = DATA_DIR / "marion_secret.txt"
environment_secret = os.environ.get("MARION_SECRET_KEY", "").strip()

if environment_secret:
    app.secret_key = environment_secret
elif secret_file.exists():
    app.secret_key = secret_file.read_text().strip()
else:
    app.secret_key = secrets.token_hex(32)
    secret_file.write_text(app.secret_key)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

DB = DATA_DIR / "marion_users.db"

def connect():
    db = sqlite3.connect(DB)
    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    db.execute("""
        CREATE INDEX IF NOT EXISTS idx_messages_user
        ON messages(user_id, id)
    """)
    return db

@app.get("/")
def home():
    return send_from_directory(".", "index.html")

@app.get("/manifest.webmanifest")
def pwa_manifest():
    return send_from_directory(".", "manifest.webmanifest",
                              mimetype="application/manifest+json")

@app.get("/service-worker.js")
def pwa_service_worker():
    response = send_from_directory(".", "service-worker.js",
                                   mimetype="application/javascript")
    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache"
    return response

@app.get("/icons/<path:filename>")
def pwa_icons(filename):
    return send_from_directory("icons", filename)

@app.get("/style.css")
def stylesheet():
    return send_from_directory(".", "style.css")

@app.get("/script.js")
def javascript():
    return send_from_directory(".", "script.js")

@app.post("/api/signup")
def signup():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip().lower()
    password = str(data.get("password", ""))

    if len(username) < 3 or len(username) > 30:
        return jsonify(error="Username must be 3–30 characters."), 400

    if len(password) < 8:
        return jsonify(error="Password must have at least 8 characters."), 400

    try:
        with connect() as db:
            cursor = db.execute(
                "INSERT INTO users(username,password) VALUES(?,?)",
                (username, generate_password_hash(password))
            )
            session.clear()
            session["user_id"] = cursor.lastrowid
        return jsonify(message="Account created successfully.")
    except sqlite3.IntegrityError:
        return jsonify(error="That username is already taken."), 409

@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip().lower()
    password = str(data.get("password", ""))

    with connect() as db:
        user = db.execute(
            "SELECT id,password FROM users WHERE username=?",
            (username,)
        ).fetchone()

    if not user or not check_password_hash(user[1], password):
        return jsonify(error="Incorrect username or password."), 401

    session.clear()
    session["user_id"] = user[0]
    return jsonify(message="Welcome to Marion AI.")

@app.get("/api/me")
def me():
    if "user_id" not in session:
        return jsonify(logged_in=False), 401
    return jsonify(logged_in=True)

@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(message="Logged out.")



@app.get("/api/history")
def chat_history():
    if "user_id" not in session:
        return jsonify(error="Please sign in first."), 401

    with connect() as db:
        rows = db.execute(
            "SELECT role, content FROM messages "
            "WHERE user_id=? ORDER BY id DESC LIMIT 100",
            (session["user_id"],)
        ).fetchall()

    rows.reverse()
    return jsonify(messages=[
        {"role": role, "content": content}
        for role, content in rows
    ])


@app.post("/api/history/clear")
def clear_chat_history():
    if "user_id" not in session:
        return jsonify(error="Please sign in first."), 401

    with connect() as db:
        db.execute(
            "DELETE FROM messages WHERE user_id=?",
            (session["user_id"],)
        )

    return jsonify(message="Chat history deleted.")



@app.post("/api/chat")
def gemini_chat():
    if "user_id" not in session:
        return jsonify(error="Please sign in first."), 401

    user_id = session["user_id"]
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()
    provider = str(data.get("provider", "gemini")).lower()

    if not message:
        return jsonify(error="Please enter a message."), 400

    if len(message) > 4000:
        return jsonify(error="Message is too long."), 400

    if provider not in ("gemini", "openrouter"):
        return jsonify(error="Unknown AI provider."), 400

    with connect() as db:
        previous = db.execute(
            "SELECT role, content FROM messages "
            "WHERE user_id=? ORDER BY id DESC LIMIT 20",
            (user_id,)
        ).fetchall()

        previous.reverse()

        db.execute(
            "INSERT INTO messages(user_id, role, content) VALUES(?,?,?)",
            (user_id, "user", message)
        )

    try:
        if provider == "openrouter":
            api_key = get_secret("OPENROUTER_API_KEY", "openrouter_key.txt")
            if not api_key:
                return jsonify(error="OpenRouter API key is missing."), 503

            messages = [
                {"role": role, "content": content}
                for role, content in previous
            ]
            messages.append({"role": "user", "content": message})

            url = "https://openrouter.ai/api/v1/chat/completions"
            payload = {
                "model": "openrouter/free",
                "messages": messages
            }
            headers = {
                "Content-Type": "application/json",
                "Authorization": "Bearer " + api_key,
                "X-OpenRouter-Title": "Marion AI"
            }

        else:
            api_key = get_secret("GEMINI_API_KEY", "gemini_key.txt")
            if not api_key:
                return jsonify(error="Gemini API key is missing."), 503

            contents = []
            for role, content in previous:
                contents.append({
                    "role": "model" if role == "assistant" else "user",
                    "parts": [{"text": content}]
                })

            contents.append({
                "role": "user",
                "parts": [{"text": message}]
            })

            url = (
                "https://generativelanguage.googleapis.com/v1beta/"
                "models/gemini-3.5-flash-lite:generateContent?key="
                + api_key
            )
            payload = {"contents": contents}
            headers = {"Content-Type": "application/json"}

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST"
        )

        with urllib.request.urlopen(req, timeout=60) as response:
            result = json.loads(response.read().decode("utf-8"))

        if provider == "openrouter":
            answer = result["choices"][0]["message"]["content"]
        else:
            answer = result["candidates"][0]["content"]["parts"][0]["text"]

        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("The AI returned an empty reply.")

        with connect() as db:
            db.execute(
                "INSERT INTO messages(user_id, role, content) VALUES(?,?,?)",
                (user_id, "assistant", answer)
            )

        return jsonify(reply=answer)

    except urllib.error.HTTPError as exc:
        print(provider + " HTTP error:", exc.code)
        print("Provider response:", exc.read().decode("utf-8", errors="replace")[:1000])
        return jsonify(error=provider.capitalize() + " rejected the request. Check the server terminal."), 502

    except Exception as exc:
        print(provider + " error:", type(exc).__name__)
        return jsonify(error=provider.capitalize() + " could not answer. Check the server terminal."), 502


@app.post("/api/document")
def generate_document():
    if "user_id" not in session:
        return jsonify(error="Please sign in first."), 401

    data = request.get_json(silent=True) or {}
    prompt = str(data.get("prompt", "")).strip()

    if not prompt:
        return jsonify(error="Describe the document you want written."), 400

    if len(prompt) > 4000:
        return jsonify(error="Document instructions are too long."), 400

    api_key = get_secret("GEMINI_API_KEY", "gemini_key.txt")
    if not api_key:
        return jsonify(error="Gemini API key is missing."), 503

    try:
        contents = [{
            "role": "user",
            "parts": [{
                "text": (
                    "You are Marion AI's document writer. "
                    "Write a complete, clear, well-organized document "
                    "based on these instructions. Return the document "
                    "content directly, with a suitable title if needed.\n\n"
                    + prompt
                )
            }]
        }]

        url = (
            "https://generativelanguage.googleapis.com/v1beta/"
            "models/gemini-3.5-flash-lite:generateContent?key="
            + api_key
        )

        req = urllib.request.Request(
            url,
            data=json.dumps({"contents": contents}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )

        with urllib.request.urlopen(req, timeout=60) as response:
            result = json.loads(response.read().decode("utf-8"))

        answer = result["candidates"][0]["content"]["parts"][0]["text"]

        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Gemini returned an empty document.")

        return jsonify(reply=answer)

    except urllib.error.HTTPError as exc:
        print("Document Gemini HTTP error:", exc.code)
        print(exc.read().decode("utf-8", errors="replace")[:1000], flush=True)
        return jsonify(error="Gemini rejected the document request. Check the server terminal."), 502

    except Exception as exc:
        print("Document generation error:", type(exc).__name__)
        return jsonify(error="Could not generate the document. Check the server terminal."), 502




@app.post("/api/image")
def generate_image():
    if "user_id" not in session:
        return jsonify(error="Please sign in first."), 401

    data = request.get_json(silent=True) or {}
    prompt = str(data.get("prompt", "")).strip()

    if not prompt:
        return jsonify(error="Describe the image you want."), 400

    if len(prompt) > 2000:
        return jsonify(error="Image description is too long."), 400

    account_id = get_secret("CLOUDFLARE_ACCOUNT_ID", "cloudflare_account_id.txt")
    api_token = get_secret("CLOUDFLARE_API_TOKEN", "cloudflare_token.txt")

    if not account_id or not api_token:
        return jsonify(error="Cloudflare credentials are missing."), 503

    try:
        url = (
            "https://api.cloudflare.com/client/v4/accounts/"
            + account_id
            + "/ai/run/@cf/black-forest-labs/flux-1-schnell"
        )

        payload = {
            "prompt": prompt,
            "steps": 4
        }

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + api_token
            },
            method="POST"
        )

        with urllib.request.urlopen(req, timeout=180) as response:
            result = json.loads(response.read().decode("utf-8"))

        image_data = result.get("result", {}).get("image")

        if not image_data:
            raise ValueError("Cloudflare returned no image data.")

        return jsonify(
            image="data:image/jpeg;base64," + image_data
        )

    except urllib.error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        print("Cloudflare image HTTP error:", exc.code, flush=True)
        print(details[:1500], flush=True)
        return jsonify(
            error="Cloudflare could not generate the image. Check the server log."
        ), 502

    except Exception as exc:
        print("Cloudflare image error:", type(exc).__name__, flush=True)
        return jsonify(
            error="Image generation failed. Check the server log."
        ), 502


@app.post("/api/film/storyboard")
def generate_film_storyboard():
    if "user_id" not in session:
        return jsonify(error="Please sign in first."), 401

    data = request.get_json(silent=True) or {}
    prompt = str(data.get("prompt", "")).strip()

    if not prompt:
        return jsonify(error="Describe the film you want to create."), 400

    if len(prompt) > 2000:
        return jsonify(error="Film description is too long."), 400

    api_key = get_secret("GEMINI_API_KEY", "gemini_key.txt")
    if not api_key:
        return jsonify(error="Gemini API key is missing."), 503

    try:
        instruction = (
            "You are Marion AI's film storyboard writer. "
            "Create exactly three connected scenes for a short film. "
            "Return ONLY valid JSON, with this exact structure: "
            '{"title":"Film title","scenes":['
            '{"title":"Scene 1 title","description":"What happens",'
            '"image_prompt":"Detailed visual prompt for an image generator"},'
            '{"title":"Scene 2 title","description":"What happens",'
            '"image_prompt":"Detailed visual prompt for an image generator"},'
            '{"title":"Scene 3 title","description":"What happens",'
            '"image_prompt":"Detailed visual prompt for an image generator"}'
            ']}. Make the scenes visually clear and consistent. '
            "Do not include markdown fences.\n\nFilm idea:\n" + prompt
        )

        contents = [{
            "role": "user",
            "parts": [{"text": instruction}]
        }]

        url = (
            "https://generativelanguage.googleapis.com/v1beta/"
            "models/gemini-3.5-flash-lite:generateContent?key="
            + api_key
        )

        req = urllib.request.Request(
            url,
            data=json.dumps({"contents": contents}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )

        result = None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=90) as response:
                    result = json.loads(response.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as exc:
                if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                    raise
                print(
                    "Gemini temporarily busy; retrying attempt",
                    attempt + 2,
                    flush=True
                )
                import time
                time.sleep(3 * (attempt + 1))
                req = urllib.request.Request(
                    url,
                    data=json.dumps({"contents": contents}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST"
                )

        answer = result["candidates"][0]["content"]["parts"][0]["text"].strip()
        answer = answer.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        storyboard = json.loads(answer)

        scenes = storyboard.get("scenes")
        if not isinstance(scenes, list) or len(scenes) != 3:
            raise ValueError("Storyboard must contain exactly three scenes.")

        for scene in scenes:
            if not isinstance(scene, dict):
                raise ValueError("Invalid scene.")
            for field in ("title", "description", "image_prompt"):
                value = scene.get(field)
                if not isinstance(value, str) or not value.strip():
                    raise ValueError("A scene is missing required information.")
                scene[field] = value.strip()[:2000]

        title = storyboard.get("title")
        if not isinstance(title, str) or not title.strip():
            title = "Marion AI Film"

        return jsonify(title=title[:120], scenes=scenes)

    except urllib.error.HTTPError as exc:
        print("Storyboard Gemini HTTP error:", exc.code, flush=True)
        print(exc.read().decode("utf-8", errors="replace")[:1000], flush=True)
        return jsonify(error="Gemini could not create the storyboard. Check the server log."), 502

    except Exception as exc:
        print("Storyboard generation error:", type(exc).__name__, flush=True)
        return jsonify(error="Could not create a valid storyboard. Check the server log."), 502



@app.post("/api/film/render")
def render_film():
    if "user_id" not in session:
        return jsonify(error="Please sign in first."), 401

    data = request.get_json(silent=True) or {}
    images = data.get("images")

    if not isinstance(images, list) or len(images) != 3:
        return jsonify(error="Exactly three scene images are required."), 400

    import base64
    import binascii
    import subprocess
    import tempfile
    import uuid

    film_dir = GENERATED_FILMS_DIR
    film_dir.mkdir(exist_ok=True)

    film_id = uuid.uuid4().hex
    output_file = film_dir / (film_id + ".mp4")

    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            image_files = []

            for index, image in enumerate(images):
                if not isinstance(image, str):
                    raise ValueError("Invalid scene image.")

                prefix = "data:image/jpeg;base64,"
                if not image.startswith(prefix):
                    raise ValueError("Scene images must be JPEG images.")

                encoded = image[len(prefix):]
                if len(encoded) > 8 * 1024 * 1024:
                    raise ValueError("A scene image is too large.")

                raw = base64.b64decode(encoded, validate=True)
                if not raw or len(raw) > 6 * 1024 * 1024:
                    raise ValueError("Invalid scene image size.")

                image_file = temp / ("scene" + str(index) + ".jpg")
                image_file.write_bytes(raw)
                image_files.append(image_file)

            command = ["ffmpeg", "-y"]

            for image_file in image_files:
                command.extend([
                    "-loop", "1",
                    "-framerate", "24",
                    "-t", "3",
                    "-i", str(image_file)
                ])

            filters = []
            for index in range(3):
                filters.append(
                    f"[{index}:v]"
                    "scale=640:360:force_original_aspect_ratio=decrease,"
                    "pad=640:360:(ow-iw)/2:(oh-ih)/2,"
                    "setsar=1,fps=24,format=yuv420p"
                    f"[v{index}]"
                )

            filters.append(
                "[v0][v1][v2]concat=n=3:v=1:a=0[outv]"
            )

            command.extend([
                "-filter_complex", ";".join(filters),
                "-map", "[outv]",
                "-t", "9",
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-threads", "2",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                str(output_file)
            ])

            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=150
            )

            if result.returncode != 0:
                print("FFmpeg render error:", result.stderr[-2000:], flush=True)
                raise RuntimeError("FFmpeg could not render the film.")

            if not output_file.exists() or output_file.stat().st_size == 0:
                raise RuntimeError("The MP4 file was not created.")

        return jsonify(
            success=True,
            video_url="/films/" + film_id + ".mp4",
            filename=film_id + ".mp4"
        )

    except (ValueError, binascii.Error) as exc:
        output_file.unlink(missing_ok=True)
        return jsonify(error=str(exc)), 400

    except subprocess.TimeoutExpired:
        output_file.unlink(missing_ok=True)
        return jsonify(error="Video rendering took too long. Please try again."), 504

    except Exception as exc:
        output_file.unlink(missing_ok=True)
        print("Film render error:", type(exc).__name__, flush=True)
        return jsonify(error="Could not render the MP4. Check the server log."), 500


@app.get("/films/<filename>")
def serve_generated_film(filename):
    import re

    if "user_id" not in session:
        return jsonify(error="Please sign in first."), 401

    if not re.fullmatch(r"[a-f0-9]{32}\.mp4", filename):
        return jsonify(error="Invalid film filename."), 400

    directory = GENERATED_FILMS_DIR
    return send_from_directory(
        str(directory),
        filename,
        mimetype="video/mp4",
        as_attachment=False
    )



@app.get("/apps/<slug>/")
def open_generated_app(slug):
    if not re.fullmatch(r"[a-f0-9]{16}", slug):
        return jsonify(error="Invalid app address."), 400
    directory = GENERATED_APPS_DIR / slug
    if not (directory / "index.html").is_file():
        return jsonify(error="Generated app not found."), 404
    return send_from_directory(str(directory), "index.html")


@app.get("/apps/<slug>/manifest.webmanifest")
def generated_app_manifest(slug):
    if not re.fullmatch(r"[a-f0-9]{16}", slug):
        return jsonify(error="Invalid app address."), 400
    directory = GENERATED_APPS_DIR / slug
    metadata_file = directory / "app.json"
    if not metadata_file.is_file():
        return jsonify(error="Generated app not found."), 404

    metadata = json.loads(metadata_file.read_text())
    base = f"/apps/{slug}/"
    manifest = {
        "id": base,
        "name": metadata["name"],
        "short_name": metadata["name"][:20],
        "start_url": base,
        "scope": base,
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#100b20",
        "theme_color": "#100b20",
        "icons": [
            {"src": base + "icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": base + "icons/icon-512.png", "sizes": "512x512", "type": "image/png"}
        ]
    }
    return app.response_class(json.dumps(manifest), mimetype="application/manifest+json")


@app.get("/apps/<slug>/service-worker.js")
def generated_app_service_worker(slug):
    if not re.fullmatch(r"[a-f0-9]{16}", slug):
        return jsonify(error="Invalid app address."), 400
    directory = GENERATED_APPS_DIR / slug
    if not (directory / "index.html").is_file():
        return jsonify(error="Generated app not found."), 404

    script = """
const CACHE = "marion-generated-APPID";
const FILES = ["./", "./manifest.webmanifest", "./icons/icon-192.png", "./icons/icon-512.png"];
self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(FILES)));
  self.skipWaiting();
});
self.addEventListener("activate", event => {
  event.waitUntil(self.clients.claim());
});
self.addEventListener("fetch", event => {
  if (event.request.method !== "GET") return;
  event.respondWith(caches.match(event.request).then(cached =>
    cached || fetch(event.request).then(response => {
      if (response.ok && new URL(event.request.url).origin === self.location.origin) {
        const copy = response.clone();
        caches.open(CACHE).then(cache => cache.put(event.request, copy));
      }
      return response;
    })
  ));
});
""".replace("APPID", slug)

    response = app.response_class(script, mimetype="application/javascript")
    response.headers["Service-Worker-Allowed"] = f"/apps/{slug}/"
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/apps/<slug>/icons/<filename>")
def generated_app_icon(slug, filename):
    if not re.fullmatch(r"[a-f0-9]{16}", slug):
        return jsonify(error="Invalid app address."), 400
    if filename not in ("icon-192.png", "icon-512.png"):
        return jsonify(error="Invalid icon."), 404
    directory = GENERATED_APPS_DIR / slug / "icons"
    return send_from_directory(str(directory), filename)


@app.post("/api/app-builder")
def generate_app():
    if "user_id" not in session:
        return jsonify(error="Please sign in first."), 401

    data = request.get_json(silent=True) or {}
    app_name = str(data.get("app_name", "")).strip()
    prompt = str(data.get("prompt", "")).strip()
    platform = str(data.get("platform", "android")).strip().lower()

    if not app_name or not prompt:
        return jsonify(error="Enter an app name and describe your app."), 400

    if len(app_name) > 80 or len(prompt) > 4000:
        return jsonify(error="The app name or description is too long."), 400

    if platform not in ("android", "web"):
        return jsonify(error="Unsupported app platform."), 400

    api_key = get_secret("GEMINI_API_KEY", "gemini_key.txt")
    if not api_key:
        return jsonify(error="Gemini API key is missing."), 503

    instructions = (
        "You are Marion AI App Builder. Create a complete, attractive, "
        "working application named " + app_name + ". "
        "Return ONLY one complete HTML document beginning with <!DOCTYPE html>. "
        "Put all CSS inside a style element and all JavaScript inside a script "
        "element. Do not use external libraries, external images, remote scripts, "
        "or external network requests. Make the layout responsive for phones. "
        "Make every visible button perform its described function. "
        "Use safe browser features and localStorage where appropriate. "
        "Do not include explanations or Markdown code fences. "
        "The requested target is " + platform + ". "
        "The app description is:\n\n" + prompt
    )

    try:
        contents = [{
            "role": "user",
            "parts": [{"text": instructions}]
        }]

        url = (
            "https://generativelanguage.googleapis.com/v1beta/"
            "models/gemini-3.5-flash-lite:generateContent?key="
            + api_key
        )

        req = urllib.request.Request(
            url,
            data=json.dumps({"contents": contents}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )

        with urllib.request.urlopen(req, timeout=90) as response:
            result = json.loads(response.read().decode("utf-8"))

        code = result["candidates"][0]["content"]["parts"][0]["text"].strip()

        if code.startswith("```"):
            code = re.sub(r"^```(?:html)?\s*", "", code)
            code = re.sub(r"\s*```$", "", code)

        if "<html" not in code.lower() or "</html>" not in code.lower():
            raise ValueError("Gemini did not return a complete HTML app.")


        slug = uuid.uuid4().hex[:16]
        root = PROJECT_DIR
        app_dir = GENERATED_APPS_DIR / slug
        icon_dir = app_dir / "icons"
        icon_dir.mkdir(parents=True, exist_ok=False)

        manifest_link = (
            '<link rel="manifest" href="./manifest.webmanifest">'
            '<meta name="theme-color" content="#100b20">'
        )
        if re.search(r"</head>", code, re.I):
            code = re.sub(r"</head>", manifest_link + "</head>", code, count=1, flags=re.I)
        else:
            code = manifest_link + code

        worker_script = """
<script>
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("./service-worker.js", {scope: "./"})
      .catch(error => console.error("Offline setup:", error));
  });
}
</script>
"""
        if re.search(r"</body>", code, re.I):
            code = re.sub(r"</body>", lambda match: worker_script + match.group(0),
                          code, count=1, flags=re.I)
        else:
            code += worker_script


        install_ui = """
<script>
(() => {
  let installPrompt = null;
  const button = document.createElement("button");
  button.textContent = "Install App";
  button.setAttribute("aria-label", "Install this app");
  button.style.cssText =
    "position:fixed;bottom:20px;right:20px;z-index:999999;" +
    "padding:14px 22px;border:0;border-radius:14px;" +
    "background:#7045c5;color:white;font-size:16px;font-weight:bold;" +
    "box-shadow:0 4px 18px #0008;cursor:pointer;";

  window.addEventListener("beforeinstallprompt", event => {
    event.preventDefault();
    installPrompt = event;
  });

  button.addEventListener("click", async () => {
    if (installPrompt) {
      installPrompt.prompt();
      const result = await installPrompt.userChoice;
      if (result.outcome === "accepted") {
        button.textContent = "App installed";
      }
      installPrompt = null;
    } else {
      alert("To install this app, open the Chrome menu and choose Install app or Add to Home screen.");
    }
  });

  document.body.appendChild(button);
})();
</script>
"""

        if re.search(r"</body>", code, re.I):
            code = re.sub(
                r"</body>",
                lambda match: install_ui + match.group(0),
                code,
                count=1,
                flags=re.I
            )
        else:
            code += install_ui

        (app_dir / "index.html").write_text(code, encoding="utf-8")
        (app_dir / "app.json").write_text(
            json.dumps({"name": app_name}, ensure_ascii=False),
            encoding="utf-8"
        )

        from PIL import Image, ImageDraw

        initials = "".join(word[0] for word in app_name.split()[:2]).upper()
        initials = initials.encode("ascii", "ignore").decode() or "A"

        for size in (192, 512):
            icon = Image.new("RGB", (size, size), "#100b20")
            draw = ImageDraw.Draw(icon)
            margin = size // 10
            draw.rounded_rectangle(
                (margin, margin, size - margin, size - margin),
                radius=size // 5, fill="#35215e"
            )
            draw.text(
                (size // 2, size // 2), initials,
                fill="white", anchor="mm"
            )
            icon.save(icon_dir / f"icon-{size}.png")

        app_url = request.url_root.rstrip("/") + f"/apps/{slug}/"
        return jsonify(
            success=True, app_name=app_name, code=code,
            app_url=app_url, slug=slug
        )


    except urllib.error.HTTPError as exc:
        print("App Builder Gemini HTTP error:", exc.code, flush=True)
        print(exc.read().decode("utf-8", errors="replace")[:1000], flush=True)
        return jsonify(error="Gemini rejected the app request. Check the server terminal."), 502

    except Exception as exc:
        print("App Builder error:", type(exc).__name__, flush=True)
        return jsonify(error="Marion AI could not generate the app. Check the server terminal."), 502


if __name__ == "__main__":
    connect().close()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), debug=False)
