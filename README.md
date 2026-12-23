# ClosetIQ — Personal Digital Wardrobe

A simple wardrobe-management web application built with Flask, PostgreSQL, HTML, CSS and JavaScript.

## Included features

- User registration and login
- Password hashing and basic password-strength rules
- A blush-themed personal home page with recent wardrobe pieces and recent wear history
- Add, edit and delete wardrobe items
- Clothing categories, clickable colour swatches (two main colours and multiple accents), seasons, occasions and garment fit style
- Photo upload, camera capture, preview and optional local background removal
- Support for complete clothing sets as one wardrobe entry
- Search and category filtering
- Private image storage through Supabase Storage
- Local image-storage fallback for development
- Mark an item as worn and view its wear history
- Edit profile and fashion preferences
- Style Studio: select or drag wardrobe items into a freeform outfit canvas; resize, rotate and arrange layers
- Lookbook: save, reopen, edit or delete outfits without duplicating clothing photos
- Photo correction: rotate existing or new photos, trim transparent margins and correct camera orientation

## Updating from ClosetIQ_Updated (keep your existing wardrobe)

1. Stop the current Flask server (Ctrl+C in its terminal).
2. Extract this ZIP into a **new folder**. Keep the previous project as a backup.
3. Copy your existing private `.env` file into the new ClosetIQ folder, alongside `app.py`. If you used local image storage instead of Supabase Storage, copy the existing `local_uploads` folder too.
4. In your existing Supabase project, open **SQL Editor → New query**. Paste and run the contents of **migration_style_studio.sql** once. It creates only two new tables and does not delete or overwrite your existing clothing items, photos, accounts or wear records.
5. In the folder containing `app.py`, run these commands:

```powershell
python -m pip install -r requirements.txt
python app.py
```

6. Sign in with your existing account. Open **Style studio** or **Lookbook** in the top navigation.

For a fresh installation, run `schema.sql` instead; it includes the new tables. The migration is additive and safe to rerun against the previous ZIP's schema. If you manually changed your database table IDs/types, back up and reconcile those changes first.

### Fixing clothing photos you already saved

Open **My wardrobe → click the item → Clothing photo**. Choose **Rotate left** or **Rotate right** until it is upright. Use **Trim empty edges** to crop transparent margins around the cutout. Preview each change; **Use original** restores the previous photo before saving. Click **Save changes** to replace the image without removing the wardrobe record.

New uploaded photos have their camera EXIF orientation corrected automatically, and transparent images are trimmed automatically when saved. Rotation is deliberately user-controlled: the app cannot reliably tell a folded pair of jeans from an upright one. A folded or rumpled garment remains folded or rumpled; no artificial clothing details are generated. For the cleanest result, lay the garment flat and use a contrasting background before capturing it.

If you have already installed background removal, no additional AI model is needed for these controls. The optional background-removal package is still installed separately via `requirements-background.txt`.

### Using Style Studio

- Click a wardrobe piece (or drag it from the picker) to add it to the canvas.
- Filter available pieces by category, occasion or name/colour.
- Drag an item to move it. Select the item and use the size and rotation sliders or the layer controls. On a keyboard, focus a canvas piece and use arrow keys to move it.
- Pick a canvas colour; enter an outfit name and an optional occasion. Save it.
- In Lookbook, reopen or delete a saved outfit. Deleting an outfit does not delete its clothes. Deleting a wardrobe item removes that piece from any linked outfits.
- A canvas holds up to 20 distinct wardrobe pieces. Only positions, sizes, rotation, layer order and wardrobe item IDs are saved — no duplicate photos or AI-generated looks.

The planner and AI styling engine are intentionally not included in this version.

## 1. Requirements

- Python 3.11 or 3.12 recommended (especially for optional image removal)
- A Supabase project (PostgreSQL database)
- A Supabase Storage bucket named `closet-images` (private)

## 2. Set up the project

Open this folder in VS Code.

Create and activate a virtual environment:

### Windows PowerShell

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Install packages:

```powershell
python -m pip install -r requirements.txt
```

## 3. Configure environment variables

1. Copy `.env.example` and rename the copy to `.env`.
2. Add your Supabase PostgreSQL connection string as `DATABASE_URL`.
3. Add your Supabase project URL and service-role key.
4. Keep `.env` private. Never upload it to GitHub or share screenshots containing credentials.
5. Keep the Storage bucket private. The service-role key must only be used by the Flask backend.

The application uses a private bucket and generates short-lived signed image URLs. The new outfit tables enable row-level security; use the same privileged server-side PostgreSQL connection from your earlier project, not the public API key. The configured bucket should allow JPEG, PNG and WebP images, with a 5 MB file-size limit.

If Supabase Storage credentials are not configured, the app uses a local `local_uploads` folder for development images. This fallback is not intended for deployment.

## 4. Create the database tables

In Supabase:
1. Open **SQL Editor**.
2. Open `schema.sql` from this project.
3. Copy its contents into a new SQL query.
4. Run the query.

This creates the tables:
- `users`
- `user_preferences`
- `clothing_items`
- `wear_logs`
- `outfits`
- `outfit_pieces`

If you already have older ClosetIQ tables with different columns, do not blindly run this schema over them. Back up your existing database and reconcile the schema first.

## 5. Run the application

```powershell
python app.py
```

Open:

http://127.0.0.1:5000

Register a new account and start adding wardrobe items.

## 6. Clothing categories and data

A complete outfit (for example, a blazer and matching palazzo) can be stored as one item under **Sets**. Individual garments can still be stored separately.

The item form supports:
- Two main colours
- Optional accent colours
- Multiple seasons
- Multiple occasions, including Ethnic
- Garment fit style (Regular Fit, Slim Fit, Loose Fit, Oversized, Crop, Fitted, Relaxed, Longline, Custom)

## 7. Photo upload, capture and background removal

- Upload photo opens your device's file picker.
- Capture photo opens the browser camera where supported. Grant camera permission, position the garment and take a photo. On mobile or when camera access is unavailable, try the device camera picker. Direct camera access requires localhost or HTTPS and a working camera.
- After choosing or capturing your photo, click **Remove background** to preview a transparent PNG. Use **Use original** to undo before saving. Existing items can also be opened in Edit and processed. Only the version you choose when saving is stored (the old image is replaced if you change it). Rotate or trim photos using the editor controls before saving.
- For the optional background-removal feature, install these packages in the same Python environment you run Flask with:

```powershell
python -m pip install -r requirements-background.txt
```

Restart Flask after installing. The lightweight U2-Net model (u2netp) downloads on the first use; this requires an internet connection and may take a while. The installed rembg library runs the model on your own Flask machine, so it does not send your clothing photos to an external background-removal API. Photos are uploaded to your configured Supabase bucket only when you save the item.

Background removal is optional: if the package or model is unavailable, the app keeps your original photo and displays an error in the form. Complex or busy backgrounds can produce imperfect cutouts; try a photograph of the garment on a plain contrasting background. The user can preview and keep the original instead.

## 8. Important security notes

- Passwords are stored as hashes, not plain text.
- User-owned database queries are scoped to the logged-in user.
- The Supabase Storage bucket should remain private.
- The service-role key is a server secret. Never put it in frontend JavaScript.
- Before deployment, set a strong random `FLASK_SECRET_KEY`, turn off Flask debug mode, and set `COOKIE_SECURE=true` when using HTTPS.
- This is an internship starter project, not a security-audited production service. Add CSRF protection, rate limiting, email verification and a production WSGI server before public production use.

## 9. Suggested first test

1. Register an account.
2. Add one top and one complete set. Try both image upload and camera capture, select two main colours and two accents, and try removing a background.
3. Search for an item by name.
4. Filter by category.
5. Edit an item and replace its image.
6. Mark an item as worn.
7. Open its wear history.
8. Update your profile preferences.
9. Open a wardrobe item with a sideways photo; rotate and trim it, then save.
10. Add two pieces to the Style Studio, move, resize, rotate and layer them, then save to Lookbook.
11. Reopen the outfit and confirm its arrangement is preserved. Edit it and save again.
12. Delete the outfit and confirm its wardrobe pieces are unchanged. Delete a test wardrobe item and confirm it disappears.

Optional local helper tests (no database or background removal required):

```powershell
python -m unittest discover -s tests
```

## Troubleshooting

### Database password authentication failed
Check that the password in `DATABASE_URL` is the current database password for your Supabase project. Use the connection string shown in Supabase's Connect panel. Do not paste the password into chat.

### Image upload fails
Check `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and `SUPABASE_BUCKET`. Confirm the private bucket exists and accepts JPEG, PNG and WebP images up to 5 MB.

### Import error
Activate the virtual environment and run:

```powershell
python -m pip install -r requirements.txt
```
