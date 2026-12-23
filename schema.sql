-- ClosetIQ database schema
-- Run this file in the Supabase SQL Editor before starting the application.

CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    phone VARCHAR(25),
    gender VARCHAR(30),
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS user_preferences (
    user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    preferred_styles TEXT[] NOT NULL DEFAULT '{}',
    preferred_occasions TEXT[] NOT NULL DEFAULT '{}',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS clothing_items (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(120) NOT NULL,
    category VARCHAR(40) NOT NULL,
    image_path TEXT,
    color_main_1 VARCHAR(40),
    color_main_2 VARCHAR(40),
    accent_colors TEXT[] NOT NULL DEFAULT '{}',
    season TEXT[] NOT NULL DEFAULT '{}',
    occasion TEXT[] NOT NULL DEFAULT '{}',
    fit_style VARCHAR(40),
    brand VARCHAR(100),
    purchase_price NUMERIC(10,2),
    purchased_on DATE,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS wear_logs (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    clothing_item_id BIGINT NOT NULL REFERENCES clothing_items(id) ON DELETE CASCADE,
    worn_on DATE NOT NULL DEFAULT CURRENT_DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_clothing_items_user ON clothing_items(user_id);
CREATE INDEX IF NOT EXISTS idx_clothing_items_category ON clothing_items(user_id, category);
CREATE INDEX IF NOT EXISTS idx_wear_logs_user_date ON wear_logs(user_id, worn_on DESC);
CREATE INDEX IF NOT EXISTS idx_wear_logs_item ON wear_logs(clothing_item_id, worn_on DESC);
-- ClosetIQ Style Studio: safe, additive update for the existing schema.
-- Run once in the Supabase SQL Editor, after schema.sql has been run.
BEGIN;

CREATE TABLE IF NOT EXISTS outfits (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(120) NOT NULL,
    occasion VARCHAR(40),
    background VARCHAR(20) NOT NULL DEFAULT 'ivory'
        CHECK (background IN ('ivory', 'blush', 'sand', 'lilac')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS outfit_pieces (
    outfit_id BIGINT NOT NULL REFERENCES outfits(id) ON DELETE CASCADE,
    clothing_item_id BIGINT NOT NULL REFERENCES clothing_items(id) ON DELETE CASCADE,
    x REAL NOT NULL CHECK (x BETWEEN 0 AND 100),
    y REAL NOT NULL CHECK (y BETWEEN 0 AND 100),
    width REAL NOT NULL CHECK (width BETWEEN 12 AND 80),
    rotation INTEGER NOT NULL CHECK (rotation BETWEEN -180 AND 180),
    layer INTEGER NOT NULL CHECK (layer BETWEEN 0 AND 19),
    PRIMARY KEY (outfit_id, clothing_item_id)
);

CREATE INDEX IF NOT EXISTS idx_outfits_user ON outfits(user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_outfit_pieces_item ON outfit_pieces(clothing_item_id);

-- These tables are accessed only by the Flask PostgreSQL connection, not by the public API.
ALTER TABLE outfits ENABLE ROW LEVEL SECURITY;
ALTER TABLE outfit_pieces ENABLE ROW LEVEL SECURITY;

COMMIT;
