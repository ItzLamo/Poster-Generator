from flask import Flask, request, render_template, jsonify
from PIL import Image, ImageOps, ImageDraw
import io
import os
import base64
import traceback

app = Flask(__name__)

# Configuration
UPLOAD_FOLDER = "uploads"
ALLOWED_EXT = {'png', 'jpg', 'jpeg', 'gif'}
POSTER_TEMPLATE = os.path.join('static', 'images', 'poster_template.png')

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 15 * 1024 * 1024  # 30MB

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXT


def get_window_box(poster):
    """Find the transparent window connected to the center of the template."""
    w, h = poster.size
    alpha = poster.split()[3]

    # No transparency at all -> template is flattened
    if alpha.getextrema()[0] > 200:
        return None

    mask = alpha.point(lambda a: 255 if a < 128 else 0)
    seed = (w // 2, int(h * 0.4))
    if mask.getpixel(seed) != 255:
        return None

    ImageDraw.floodfill(mask, seed, 128, thresh=0)
    mask = mask.point(lambda a: 255 if a == 128 else 0)
    return mask.getbbox()


def fallback_box(poster):
    w, h = poster.size
    return (int(w * 0.047), int(h * 0.103), int(w * 0.953), int(h * 0.81))


@app.route("/")
def home():
    return render_template("upload.html")


@app.route("/generate", methods=["POST"])
def generate():
    try:
        if 'image' not in request.files:
            return jsonify({"error": "No image uploaded"}), 400
        file = request.files['image']
        if file.filename == "":
            return jsonify({"error": "No image selected"}), 400
        if not allowed_file(file.filename):
            return jsonify({"error": "File type not allowed"}), 400
        if not os.path.exists(POSTER_TEMPLATE):
            return jsonify({"error": f"Template not found at {POSTER_TEMPLATE}"}), 500

        img = ImageOps.exif_transpose(Image.open(file)).convert("RGBA")
        poster = Image.open(POSTER_TEMPLATE).convert("RGBA")

        box = get_window_box(poster) or fallback_box(poster)
        left, top, right, bottom = box

        fitted = ImageOps.fit(img, (right - left, bottom - top),
                              method=Image.LANCZOS, centering=(0.5, 0.4))

        canvas = Image.new("RGBA", poster.size, (255, 255, 255, 255))
        canvas.paste(fitted, (left, top))
        result = Image.alpha_composite(canvas, poster)

        buf = io.BytesIO()
        result.convert("RGB").save(buf, format="PNG")
        image_base64 = base64.b64encode(buf.getvalue()).decode("utf-8")

        return jsonify({"success": True,
                        "image": f"data:image/png;base64,{image_base64}"})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": f"{type(e).__name__}: {e}"}), 500


if __name__ == "__main__":
    app.run(debug=True)