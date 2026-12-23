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
