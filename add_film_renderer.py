from pathlib import Path

p = Path("server.py")
s = p.read_text()

if '@app.post("/api/film/render")' in s:
    print("Film renderer already exists. No changes made.")
    raise SystemExit

marker = '\nif __name__ == "__main__":'
if marker not in s:
    raise SystemExit("Could not find insertion point. No changes made.")

code = r'''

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

    film_dir = Path(__file__).resolve().parent / "generated_films"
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

    directory = Path(__file__).resolve().parent / "generated_films"
    return send_from_directory(
        str(directory),
        filename,
        mimetype="video/mp4",
        as_attachment=False
    )
'''

s = s.replace(marker, code + marker, 1)
p.write_text(s)
print("MP4 rendering endpoint added.")
