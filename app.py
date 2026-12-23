import os
import uuid
import secrets
from io import BytesIO
from datetime import date
from functools import wraps

import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, abort, jsonify, send_file
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from outfit_tools import BACKGROUNDS, OCCASIONS, validate_outfit
from image_tools import MAX_IMAGE_BYTES, read_upload, validate_image, remove_background, BackgroundUnavailable, tidy_photo

try:
    from supabase import create_client
except ImportError:
    create_client = None

load_dotenv()

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("FLASK_SECRET_KEY", "change-this-before-running"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower() == "true",
    MAX_CONTENT_LENGTH=MAX_IMAGE_BYTES + 1024 * 1024,  # Allow multipart form overhead.
)

BUCKET = os.getenv("SUPABASE_BUCKET", "closet-images")


def get_db():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is missing. Add it to your .env file.")
    return psycopg.connect(database_url, row_factory=dict_row)


def storage_client():
    if create_client is None:
        return None
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        return None
    return create_client(url, key)


def signed_image_url(path):
    if not path:
        return None
    if path.startswith("local:"):
        return url_for("uploaded_file", filename=path[6:])
    client = storage_client()
    if client:
        try:
            result = client.storage.from_(BUCKET).create_signed_url(path, 3600)
            return result.get("signedURL") or result.get("signedUrl")
        except Exception:
            app.logger.exception("Could not create signed image URL")
    return None


def selected_upload():
    """Upload and camera use the same storage flow."""
    for field in ("image", "image_camera"):
        photo = request.files.get(field)
        if photo and photo.filename:
            return photo
    return None


def save_image(file):
    content = read_upload(file)
    if content is None:
        return None
    content = tidy_photo(content)
    extension, content_type = validate_image(content)
    object_name = f"{session['user_id']}/{uuid.uuid4().hex}.{extension}"

    client = storage_client()
    if client:
        client.storage.from_(BUCKET).upload(
            path=object_name,
            file=content,
            file_options={"content-type": content_type, "upsert": "false"},
        )
        return object_name

    # Local-only development fallback. For deployment, configure the private Supabase bucket.
    upload_dir = os.path.join(app.root_path, "local_uploads")
    os.makedirs(upload_dir, exist_ok=True)
    local_name = f"{uuid.uuid4().hex}.{extension}"
    with open(os.path.join(upload_dir, local_name), "wb") as destination:
        destination.write(content)
    return f"local:{local_name}"


def delete_image(path):
    if not path:
        return
    if path.startswith("local:"):
        local_path = os.path.join(app.root_path, "local_uploads", path[6:])
        if os.path.exists(local_path):
            os.remove(local_path)
        return
    client = storage_client()
    if client:
        try:
            client.storage.from_(BUCKET).remove([path])
        except Exception:
            app.logger.exception("Could not delete stored image")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "info")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def owned_item(item_id):
    with get_db() as conn:
        item = conn.execute(
            "SELECT * FROM clothing_items WHERE id = %s AND user_id = %s",
            (item_id, session["user_id"]),
        ).fetchone()
    if not item:
        abort(404)
    return item


def normalise_occasions(values):
    return list(dict.fromkeys("Ethnic" if value == "Marriage" else value for value in values))


def photo_for_preview():
    """Fetch a staged upload or the logged-in user's existing image."""
    photo = request.files.get("image")
    if photo and photo.filename:
        return read_upload(photo)
    item_id = request.form.get("item_id", type=int)
    if not item_id:
        raise ValueError("Choose a photo first.")
    item = owned_item(item_id)
    path = item["image_path"]
    if not path:
        raise ValueError("This item has no photo.")
    if path.startswith("local:"):
        with open(os.path.join(app.root_path, "local_uploads",
                               secure_filename(path[6:])), "rb") as source:
            return source.read(MAX_IMAGE_BYTES + 1)
    client = storage_client()
    if not client:
        raise ValueError("Photo storage is not configured.")
    return client.storage.from_(BUCKET).download(path)


@app.route("/photos/adjust", methods=["POST"])
@login_required
def adjust_photo():
    """Preview rotation and trimmed transparent margins, without saving anything."""
    if request.headers.get("X-ClosetIQ-Photo") != "preview":
        return jsonify(error="Open the clothing form to adjust your photo."), 400
    try:
        content = tidy_photo(photo_for_preview(), request.form.get("rotation", 0, type=int))
        extension, mime = validate_image(content)
        return send_file(BytesIO(content), mimetype=mime,
                         download_name=f"clothing.{extension}", max_age=0)
    except ValueError as error:
        return jsonify(error=str(error)), 400
    except Exception as error:
        from werkzeug.exceptions import HTTPException
        if isinstance(error, HTTPException):
            raise
        app.logger.exception("Photo adjustment failed")
        return jsonify(error="Could not adjust this photo. Your saved photo is unchanged."), 500


@app.route("/photos/remove-background", methods=["POST"])
@login_required
def remove_photo_background():
    """Preview a cutout without changing the database or storing another photo."""
    # A custom header prevents a cross-origin HTML form from triggering model work.
    if request.headers.get("X-ClosetIQ-Photo") != "preview":
        return jsonify(error="Open the clothing form to remove a background."), 400
    try:
        content = photo_for_preview()
        cutout = tidy_photo(remove_background(content))
        extension, mime = validate_image(cutout)
        return send_file(BytesIO(cutout), mimetype=mime,
                         download_name=f"clothing-cutout.{extension}", max_age=0)
    except BackgroundUnavailable as error:
        return jsonify(error=str(error)), 503
    except ValueError as error:
        return jsonify(error=str(error)), 400
    except Exception as error:
        from werkzeug.exceptions import HTTPException
        if isinstance(error, HTTPException):
            raise
        app.logger.exception("Background removal failed")
        return jsonify(error="Could not remove this background. You can still use your original photo."), 500


@app.route("/")
def index():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip() or None
        gender = request.form.get("gender", "").strip() or None
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Name, email and password are required.", "error")
            return render_template("register.html")

        if len(password) < 8 or not any(c.isupper() for c in password) or not any(c.isdigit() for c in password) or not any(not c.isalnum() for c in password):
            flash("Use at least 8 characters, including an uppercase letter, a number and a special character.", "error")
            return render_template("register.html")

        try:
            with get_db() as conn:
                user = conn.execute(
                    """INSERT INTO users (name, email, phone, gender, password_hash)
                       VALUES (%s, %s, %s, %s, %s)
                       RETURNING id, name""",
                    (name, email, phone, gender, generate_password_hash(password)),
                ).fetchone()
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            flash("Your account is ready. Welcome to ClosetIQ!", "success")
            return redirect(url_for("dashboard"))
        except psycopg.errors.UniqueViolation:
            flash("An account with this email already exists.", "error")
        except Exception:
            app.logger.exception("Registration failed")
            flash("We couldn't create your account. Check your database setup and try again.", "error")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with get_db() as conn:
            user = conn.execute(
                "SELECT id, name, password_hash FROM users WHERE email = %s",
                (email,),
            ).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.", "error")
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    with get_db() as conn:
        stats = conn.execute(
            """SELECT COUNT(*) AS total_items,
                      COUNT(DISTINCT category) AS categories
               FROM clothing_items WHERE user_id = %s""",
            (session["user_id"],),
        ).fetchone()
        recent = conn.execute(
            """SELECT * FROM clothing_items
               WHERE user_id = %s ORDER BY created_at DESC LIMIT 4""",
            (session["user_id"],),
        ).fetchall()
        worn_count = conn.execute(
            """SELECT COUNT(*) AS total FROM wear_logs
               WHERE user_id = %s AND worn_on >= CURRENT_DATE - INTERVAL '30 days'""",
            (session["user_id"],),
        ).fetchone()["total"]
        recent_worn = conn.execute(
            """SELECT c.id, c.name, c.image_path, MAX(w.worn_on) AS last_worn
               FROM clothing_items c JOIN wear_logs w ON c.id = w.clothing_item_id
               WHERE c.user_id = %s AND w.user_id = %s
               GROUP BY c.id, c.name, c.image_path
               ORDER BY last_worn DESC, MAX(w.created_at) DESC LIMIT 4""",
            (session["user_id"], session["user_id"]),
        ).fetchall()
    for item in recent + recent_worn:
        item["image_url"] = signed_image_url(item["image_path"])
    return render_template("dashboard.html", stats=stats, recent=recent,
                           worn_count=worn_count, recent_worn=recent_worn)


@app.route("/wardrobe")
@login_required
def wardrobe():
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    query = "SELECT * FROM clothing_items WHERE user_id = %s"
    params = [session["user_id"]]
    if search:
        query += " AND (name ILIKE %s OR brand ILIKE %s OR color_main_1 ILIKE %s OR color_main_2 ILIKE %s OR array_to_string(accent_colors, ', ') ILIKE %s)"
        term = f"%{search}%"
        params.extend([term, term, term, term, term])
    if category:
        query += " AND category = %s"
        params.append(category)
    query += " ORDER BY created_at DESC"

    with get_db() as conn:
        items = conn.execute(query, params).fetchall()
    for item in items:
        item["image_url"] = signed_image_url(item["image_path"])
    return render_template(
        "wardrobe.html", items=items, search=search, selected_category=category,
        categories=["Tops", "Bottoms", "Dresses", "Sets", "Shoes", "Accessories", "Outerwear", "Other"]
    )


@app.route("/items/add", methods=["GET", "POST"])
@login_required
def add_item():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        if not name or not category:
            flash("Item name and category are required.", "error")
            return render_template("item_form.html", item=None, mode="Add")

        image_path = None
        try:
            image_path = save_image(selected_upload())
            with get_db() as conn:
                conn.execute(
                    """INSERT INTO clothing_items
                       (user_id, name, category, image_path, color_main_1, color_main_2,
                        accent_colors, season, occasion, fit_style, brand, purchase_price,
                        purchased_on, notes)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                    (
                        session["user_id"], name, category, image_path,
                        request.form.get("color_main_1") or None,
                        request.form.get("color_main_2") or None,
                        request.form.getlist("accent_colors"),
                        request.form.getlist("season"),
                        normalise_occasions(request.form.getlist("occasion")),
                        request.form.get("fit_style") or None,
                        request.form.get("brand") or None,
                        request.form.get("purchase_price") or None,
                        request.form.get("purchased_on") or None,
                        request.form.get("notes") or None,
                    ),
                )
            flash("Clothing item added to your wardrobe.", "success")
            return redirect(url_for("wardrobe"))
        except ValueError as error:
            if image_path:
                delete_image(image_path)
            flash(str(error), "error")
        except Exception:
            if image_path:
                delete_image(image_path)
            app.logger.exception("Could not add clothing item")
            flash("Could not save the item. Check your database and image-storage settings.", "error")
    return render_template("item_form.html", item=None, mode="Add")


@app.route("/items/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def edit_item(item_id):
    item = owned_item(item_id)
    if request.method == "POST":
        new_image_path = item["image_path"]
        uploaded = selected_upload()
        try:
            if not request.form.get("name", "").strip() or not request.form.get("category", "").strip():
                raise ValueError("Item name and category are required.")
            if uploaded and uploaded.filename:
                new_image_path = save_image(uploaded)
            with get_db() as conn:
                conn.execute(
                    """UPDATE clothing_items SET
                       name=%s, category=%s, color_main_1=%s, color_main_2=%s,
                       accent_colors=%s, season=%s, occasion=%s, fit_style=%s,
                       brand=%s, purchase_price=%s, purchased_on=%s, notes=%s,
                       image_path=%s, updated_at=NOW()
                       WHERE id=%s AND user_id=%s""",
                    (
                        request.form.get("name", "").strip(),
                        request.form.get("category", "").strip(),
                        request.form.get("color_main_1") or None,
                        request.form.get("color_main_2") or None,
                        request.form.getlist("accent_colors"),
                        request.form.getlist("season"),
                        normalise_occasions(request.form.getlist("occasion")),
                        request.form.get("fit_style") or None,
                        request.form.get("brand") or None,
                        request.form.get("purchase_price") or None,
                        request.form.get("purchased_on") or None,
                        request.form.get("notes") or None,
                        new_image_path, item_id, session["user_id"],
                    ),
                )
            if new_image_path != item["image_path"]:
                delete_image(item["image_path"])
            flash("Item updated.", "success")
            return redirect(url_for("wardrobe"))
        except ValueError as error:
            if new_image_path != item["image_path"]:
                delete_image(new_image_path)
            flash(str(error), "error")
        except Exception:
            if new_image_path != item["image_path"]:
                delete_image(new_image_path)
            app.logger.exception("Could not update clothing item")
            flash("Could not update this item. Please check the details and try again.", "error")

    item["image_url"] = signed_image_url(item["image_path"])
    return render_template("item_form.html", item=item, mode="Edit")


@app.route("/items/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_item(item_id):
    item = owned_item(item_id)
    with get_db() as conn:
        conn.execute("DELETE FROM clothing_items WHERE id=%s AND user_id=%s", (item_id, session["user_id"]))
    delete_image(item["image_path"])
    flash("Item removed from your wardrobe.", "success")
    return redirect(url_for("wardrobe"))


@app.route("/items/<int:item_id>/worn", methods=["POST"])
@login_required
def mark_worn(item_id):
    owned_item(item_id)
    worn_on = request.form.get("worn_on") or date.today().isoformat()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO wear_logs (user_id, clothing_item_id, worn_on) VALUES (%s, %s, %s)",
            (session["user_id"], item_id, worn_on),
        )
    flash("Wear activity recorded.", "success")
    return redirect(request.referrer or url_for("wardrobe"))


@app.route("/items/<int:item_id>/history")
@login_required
def wear_history(item_id):
    item = owned_item(item_id)
    with get_db() as conn:
        logs = conn.execute(
            """SELECT worn_on, created_at FROM wear_logs
               WHERE clothing_item_id=%s AND user_id=%s
               ORDER BY worn_on DESC, created_at DESC""",
            (item_id, session["user_id"]),
        ).fetchall()
    return render_template("history.html", item=item, logs=logs)


# Manual Style Studio ---------------------------------------------------------

def studio_piece(row):
    return {"id": row["clothing_item_id"], "x": row["x"], "y": row["y"],
            "width": row["width"], "rotation": row["rotation"]}


@app.route("/studio", defaults={"outfit_id": None}, methods=["GET", "POST"])
@app.route("/outfits/<int:outfit_id>/edit", methods=["GET", "POST"])
@login_required
def style_studio(outfit_id):
    user_id = session["user_id"]
    if request.method == "POST":
        # A custom header and JSON body prevent ordinary cross-origin form submissions.
        if request.headers.get("X-ClosetIQ-Studio") != "save" or not request.is_json:
            return jsonify(error="Open the Style Studio to save an outfit."), 400
        try:
            name, occasion, background, layout = validate_outfit(request.get_json(silent=True))
            ids = [piece[0] for piece in layout]
            with get_db() as conn:
                if outfit_id is not None:
                    owned = conn.execute(
                        "SELECT id FROM outfits WHERE id=%s AND user_id=%s FOR UPDATE",
                        (outfit_id, user_id)).fetchone()
                    if not owned:
                        return jsonify(error="Outfit not found."), 404
                items = conn.execute(
                    "SELECT id FROM clothing_items WHERE user_id=%s AND id=ANY(%s) FOR KEY SHARE",
                    (user_id, ids)).fetchall()
                if {item["id"] for item in items} != set(ids):
                    return jsonify(error="A wardrobe piece is no longer available. Reopen the studio."), 400
                if outfit_id is None:
                    outfit_id = conn.execute(
                        """INSERT INTO outfits(user_id,name,occasion,background)
                           VALUES (%s,%s,%s,%s) RETURNING id""",
                        (user_id, name, occasion, background)).fetchone()["id"]
                else:
                    conn.execute(
                        """UPDATE outfits SET name=%s,occasion=%s,background=%s,updated_at=NOW()
                           WHERE id=%s AND user_id=%s""",
                        (name, occasion, background, outfit_id, user_id))
                    conn.execute("DELETE FROM outfit_pieces WHERE outfit_id=%s", (outfit_id,))
                with conn.cursor() as cursor:
                    cursor.executemany(
                        """INSERT INTO outfit_pieces
                           (outfit_id,clothing_item_id,x,y,width,rotation,layer)
                           VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                        [(outfit_id, *piece) for piece in layout])
            flash("Your outfit has been saved to your lookbook.", "success")
            return jsonify(url=url_for("lookbook"))
        except ValueError as error:
            return jsonify(error=str(error)), 400
        except psycopg.errors.UndefinedTable:
            return jsonify(error="Run migration_style_studio.sql in Supabase before saving outfits."), 503
        except Exception:
            app.logger.exception("Outfit save failed")
            return jsonify(error="Could not save the outfit. Your canvas is still here. Try again."), 500

    initial = {"name": "", "occasion": "", "background": "ivory", "pieces": []}
    try:
        with get_db() as conn:
            items = conn.execute(
                """SELECT id,name,category,image_path,color_main_1,color_main_2,accent_colors,occasion
                   FROM clothing_items WHERE user_id=%s ORDER BY created_at DESC""",
                (user_id,)).fetchall()
            if outfit_id is not None:
                outfit = conn.execute("SELECT * FROM outfits WHERE id=%s AND user_id=%s",
                                      (outfit_id, user_id)).fetchone()
                if not outfit:
                    abort(404)
                rows = conn.execute(
                    """SELECT p.* FROM outfit_pieces p JOIN clothing_items c ON c.id=p.clothing_item_id
                       WHERE p.outfit_id=%s AND c.user_id=%s ORDER BY p.layer""",
                    (outfit_id, user_id)).fetchall()
                initial = {"name": outfit["name"], "occasion": outfit["occasion"] or "",
                           "background": outfit["background"],
                           "pieces": [studio_piece(row) for row in rows]}
    except psycopg.errors.UndefinedTable:
        flash("Run migration_style_studio.sql in Supabase to enable the Style Studio.", "info")
        return redirect(url_for("wardrobe"))
    for item in items:
        item["image_url"] = signed_image_url(item.pop("image_path"))
        item["occasion"] = normalise_occasions(item["occasion"] or [])
    start_id = request.args.get("item", type=int) if outfit_id is None else None
    return render_template("studio.html", items=items, initial=initial, outfit_id=outfit_id,
                           start_id=start_id, occasions=OCCASIONS, backgrounds=BACKGROUNDS)


@app.route("/lookbook")
@login_required
def lookbook():
    user_id = session["user_id"]
    try:
        with get_db() as conn:
            outfits = conn.execute(
                "SELECT * FROM outfits WHERE user_id=%s ORDER BY updated_at DESC",
                (user_id,)).fetchall()
            rows = conn.execute(
                """SELECT p.*, c.name, c.image_path
                   FROM outfit_pieces p JOIN outfits o ON o.id=p.outfit_id
                   JOIN clothing_items c ON c.id=p.clothing_item_id
                   WHERE o.user_id=%s AND c.user_id=%s ORDER BY p.outfit_id,p.layer""",
                (user_id, user_id)).fetchall()
    except psycopg.errors.UndefinedTable:
        flash("Run migration_style_studio.sql in Supabase to enable your Lookbook.", "info")
        return redirect(url_for("wardrobe"))
    lookup = {outfit["id"]: outfit for outfit in outfits}
    for outfit in outfits:
        outfit["pieces"] = []
    urls = {}
    for row in rows:
        path = row["image_path"]
        if path not in urls:
            urls[path] = signed_image_url(path)
        row["image_url"] = urls[path]
        lookup[row["outfit_id"]]["pieces"].append(row)
    if not session.get("outfit_csrf"):
        session["outfit_csrf"] = secrets.token_urlsafe(32)
    return render_template("lookbook.html", outfits=outfits, delete_token=session["outfit_csrf"])


@app.route("/outfits/<int:outfit_id>/delete", methods=["POST"])
@login_required
def delete_outfit(outfit_id):
    token = session.get("outfit_csrf")
    if not token or not secrets.compare_digest(token, request.form.get("csrf_token", "")):
        abort(400)
    with get_db() as conn:
        result = conn.execute("DELETE FROM outfits WHERE id=%s AND user_id=%s",
                              (outfit_id, session["user_id"]))
        if not result.rowcount:
            abort(404)
    flash("Outfit removed. Your wardrobe pieces are unchanged.", "success")
    return redirect(url_for("lookbook"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    with get_db() as conn:
        user = conn.execute(
            "SELECT id, name, email, phone, gender FROM users WHERE id=%s",
            (session["user_id"],),
        ).fetchone()
        preferences = conn.execute(
            "SELECT preferred_styles, preferred_occasions FROM user_preferences WHERE user_id=%s",
            (session["user_id"],),
        ).fetchone()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip() or None
        gender = request.form.get("gender", "").strip() or None
        styles = request.form.getlist("preferred_styles")
        occasions = normalise_occasions(request.form.getlist("preferred_occasions"))
        if not name:
            flash("Name cannot be empty.", "error")
            return render_template("profile.html", user=user, preferences=preferences)
        with get_db() as conn:
            conn.execute(
                "UPDATE users SET name=%s, phone=%s, gender=%s WHERE id=%s",
                (name, phone, gender, session["user_id"]),
            )
            conn.execute(
                """INSERT INTO user_preferences (user_id, preferred_styles, preferred_occasions)
                   VALUES (%s, %s, %s)
                   ON CONFLICT (user_id) DO UPDATE SET
                   preferred_styles=EXCLUDED.preferred_styles,
                   preferred_occasions=EXCLUDED.preferred_occasions,
                   updated_at=NOW()""",
                (session["user_id"], styles, occasions),
            )
        session["user_name"] = name
        flash("Profile and preferences updated.", "success")
        return redirect(url_for("profile"))

    return render_template("profile.html", user=user, preferences=preferences)


@app.route("/local-uploads/<path:filename>")
@login_required
def uploaded_file(filename):
    from flask import send_from_directory
    with get_db() as conn:
        item = conn.execute(
            "SELECT id FROM clothing_items WHERE user_id=%s AND image_path=%s",
            (session["user_id"], f"local:{filename}"),
        ).fetchone()
    if not item:
        abort(404)
    return send_from_directory(os.path.join(app.root_path, "local_uploads"), filename)


@app.errorhandler(413)
def too_large(_error):
    if request.endpoint in ("remove_photo_background", "adjust_photo"):
        return jsonify(error="Please choose a photo under 5 MB."), 413
    flash("Image is too large. Please choose an image under 5 MB.", "error")
    return redirect(request.referrer or url_for("wardrobe"))


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "true").lower() == "true")
