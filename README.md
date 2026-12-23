ClosetIQ
A personal digital wardrobe and outfit styling web application.

ClosetIQ helps users organise their clothes, create outfits from items they already own, and keep track of what they wear. It was developed as a BCA internship project using Python and Flask.
Problem statement
People often have plenty of clothes but still struggle to decide what to wear. A physical wardrobe makes it difficult to view every item at once, remember previous outfits, and experiment with new combinations. ClosetIQ brings these tasks together in a digital wardrobe and a simple visual outfit editor.
Features
Module	Functionality
User accounts	Registration, login, password hashing and editable fashion preferences
Digital wardrobe	Add, edit, search, filter and delete clothing items
Clothing details	Categories, multiple colours, seasons, occasions, fit, brand and purchase details
Photo editor	Upload or capture photos, remove backgrounds optionally, rotate images and trim transparent edges
Style Studio	Arrange clothing on a canvas by dragging, resizing, rotating and changing layer order
Lookbook	Name, save, reopen, edit and delete outfit combinations
Wear history	Record when individual clothes are worn and view previous wear activity
Personal overview	See recently added clothing and recently worn items
Style Studio is a manual outfit builder, not an automatic AI outfit generator. Users can experiment freely with their own clothes without relying on a recommendation engine.
Technology stack
Layer	Technology
Frontend	HTML, CSS, JavaScript, Jinja templates
Backend	Python, Flask
Database	PostgreSQL (Supabase), psycopg
Image storage	Supabase Storage
Image processing	Pillow; optional rembg background removal
Authentication	Flask sessions and Werkzeug password hashing
How it works
1. Register or log in to your account.
2. Add clothing items with photos and relevant details.
3. Open Style Studio and select or drag pieces onto the outfit canvas.
4. Adjust their sizes, positions, rotation and layer order.
5. Name and save the outfit to your Lookbook.
6. Reopen saved outfits or record individual clothing items as worn.
Outfits reference existing wardrobe items rather than storing extra copies of their photos.
Database design
Table	Purpose
users	User profiles and password hashes
user_preferences	Preferred styles and occasions
clothing_items	Clothing details and stored image references
wear_logs	Individual item wear history
outfits	Saved outfit names, occasions and canvas backgrounds
outfit_pieces	Clothing references and saved canvas positions, sizes, rotations and layers
Each user can own multiple clothing items and outfits. The outfit_pieces table links outfits to their clothing items, allowing the same item to appear in multiple outfits.
Getting started
1. Prerequisites
- Python 3.11 or 3.12 recommended
- Git
- A Supabase project with a PostgreSQL database
- A private Supabase Storage bucket named closet-images (for cloud image storage)
2. Clone the repository and install dependencies
git clone https://github.com/nainisha18/ClosetIQ.git
cd ClosetIQ
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
On macOS/Linux, activate the virtual environment with source venv/bin/activate.
3. Set up the database and image storage
1. Open SQL Editor in your Supabase project.
2. Run the contents of [schema.sql](schema.sql) to create the required tables.
3. Create a private Storage bucket called closet-images that allows JPEG, PNG and WebP files up to 5 MB.
If upgrading an earlier ClosetIQ installation with the original database schema, run [migration_style_studio.sql](migration_style_studio.sql) instead of creating a fresh database. Back up existing data first if the schema has been customised.
4. Configure environment variables
Create a file called .env in the project root (next to app.py) and replace the following placeholders with your own settings:
FLASK_SECRET_KEY=your-generated-random-secret
FLASK_DEBUG=true
COOKIE_SECURE=false

DATABASE_URL=your-supabase-postgresql-connection-string
SUPABASE_URL=https://your-project-id.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your-server-side-service-role-key
SUPABASE_BUCKET=closet-images
Generate a random Flask secret key with:
python -c "import secrets; print(secrets.token_hex(32))"
Use the PostgreSQL connection string provided by your Supabase project. The service-role key is for the Flask backend only. Never commit your real .env file or expose credentials in frontend code.

If Supabase Storage credentials are not configured, uploaded images are saved in the local local_uploads/ directory for development. The PostgreSQL database connection is still required.
5. Enable optional background removal
The project works without the background-removal model. To enable it, install the optional dependencies:
python -m pip install -r requirements-background.txt
The lightweight U2-Net model downloads on first use. Background removal then runs on the machine hosting Flask; garment photos are not sent to a separate background-removal API. Camera capture requires browser permission and localhost or HTTPS.
6. Run ClosetIQ
python app.py
Open http://127.0.0.1:5000, create an account and add your first piece.
Project structure
ClosetIQ/
├── app.py                      # Flask routes and database operations
├── image_tools.py              # Photo validation, correction and background removal
├── outfit_tools.py             # Outfit layout validation
├── schema.sql                  # Database schema
├── migration_style_studio.sql  # Additive update for older installations
├── requirements.txt
├── requirements-background.txt
├── templates/                  # Jinja HTML templates
├── static/
│   ├── css/style.css
│   └── js/
│       ├── app.js
│       └── studio.js
└── tests/test_helpers.py
Testing
Run the included unit tests for image correction and outfit layout validation:
python -m unittest discover -s tests
For a manual test, create an account, add clothing photos, build and save an outfit, reopen it from the Lookbook, and verify that deleting the outfit does not delete the original clothing items.
Current limitations and future scope
- AI-assisted styling: Explore a fashion compatibility model to suggest outfit combinations.
- Outfit planner: Schedule saved outfits for upcoming dates and occasions.
- Wardrobe insights: Add statistics on most-worn and rarely worn pieces.
- Photo correction: Automatic camera orientation and transparent-edge trimming are supported, but users rotate sideways garments themselves; the editor does not unfold or reshape clothing.
Security and privacy
Passwords are hashed, wardrobe and outfit operations are scoped to the signed-in user, and cloud photos use a private storage bucket with signed image URLs. Local uploads and environment credentials are excluded by .gitignore.

ClosetIQ is a local development and educational project. Before public production deployment, configure a strong secret key, disable Flask debug mode, use HTTPS with secure cookies, and strengthen protections such as CSRF, rate limiting, and account verification.
Developed as a BCA internship project.