"""Validate an outfit layout independently of the browser."""
import math

BACKGROUNDS = ("ivory", "blush", "sand", "lilac")
OCCASIONS = ("Casual", "College", "Work", "Party", "Wedding", "Ethnic",
             "Festive", "Travel", "Formal", "Daily wear")


def validate_outfit(data):
    if not isinstance(data, dict):
        raise ValueError("Missing outfit details.")
    name = data.get("name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
        raise ValueError("Enter an outfit name (up to 120 characters).")
    occasion = data.get("occasion") or None
    if occasion is not None and occasion not in OCCASIONS:
        raise ValueError("Choose a valid occasion.")
    background = data.get("background")
    if background not in BACKGROUNDS:
        raise ValueError("Choose a canvas colour.")
    pieces = data.get("pieces")
    if not isinstance(pieces, list) or not 1 <= len(pieces) <= 20:
        raise ValueError("Add between 1 and 20 wardrobe pieces.")

    def number(value, lower, upper):
        if type(value) not in (int, float) or not math.isfinite(value) or not lower <= value <= upper:
            raise ValueError("A piece has an invalid position or size.")
        return round(value, 3)

    layout = []
    seen = set()
    for layer, piece in enumerate(pieces):
        if not isinstance(piece, dict):
            raise ValueError("Invalid wardrobe piece.")
        item_id = piece.get("id")
        if type(item_id) is not int or not 0 < item_id <= 2**63-1 or item_id in seen:
            raise ValueError("Choose each wardrobe piece only once.")
        seen.add(item_id)
        width = number(piece.get("width"), 12, 80)
        x = number(piece.get("x"), 0, 100)
        y = number(piece.get("y"), 0, 100)
        rotation = round(number(piece.get("rotation"), -180, 180))
        # The board has a 4:5 aspect ratio. Keep each square inside it.
        # Small rounding tolerance lets the frontend store decimal positions.
        x = max(width/2, min(100-width/2, x))
        y = max(width*.4, min(100-width*.4, y))
        layout.append((item_id, x, y, width, rotation, layer))
    return name.strip(), occasion, background, layout
