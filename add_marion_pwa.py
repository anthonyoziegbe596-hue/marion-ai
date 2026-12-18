from pathlib import Path

p = Path("server.py")
s = p.read_text()

marker = '@app.post("/api/app-builder")'

routes = r'''
@app.get("/apps/<slug>/")
def open_generated_app(slug):
    if not re.fullmatch(r"[a-f0-9]{16}", slug):
        return jsonify(error="Invalid app address."), 400
    directory = Path(__file__).resolve().parent / "generated_apps" / slug
    if not (directory / "index.html").is_file():
        return jsonify(error="Generated app not found."), 404
    return send_from_directory(str(directory), "index.html")


@app.get("/apps/<slug>/manifest.webmanifest")
def generated_app_manifest(slug):
    if not re.fullmatch(r"[a-f0-9]{16}", slug):
        return jsonify(error="Invalid app address."), 400
    directory = Path(__file__).resolve().parent / "generated_apps" / slug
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
    directory = Path(__file__).resolve().parent / "generated_apps" / slug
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
    directory = Path(__file__).resolve().parent / "generated_apps" / slug / "icons"
    return send_from_directory(str(directory), filename)


'''

if "def open_generated_app(slug):" not in s:
    if marker not in s:
        raise SystemExit("App Builder route not found. No changes made.")
    s = s.replace(marker, routes + marker, 1)

old = '        return jsonify(success=True, app_name=app_name, code=code)'
new = '''
        slug = uuid.uuid4().hex[:16]
        root = Path(__file__).resolve().parent
        app_dir = root / "generated_apps" / slug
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

        app_url = f"http://localhost:8080/apps/{slug}/"
        return jsonify(
            success=True, app_name=app_name, code=code,
            app_url=app_url, slug=slug
        )
'''

if old in s:
    s = s.replace(old, new, 1)
elif "app_url = " not in s:
    raise SystemExit("App Builder response line not found. No changes made.")

p.write_text(s)
print("PWA server patch applied.")
