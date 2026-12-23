import io
import unittest

from PIL import Image, ImageDraw
from image_tools import tidy_photo
from outfit_tools import validate_outfit


class PhotoTests(unittest.TestCase):
    def setUp(self):
        im = Image.new("RGBA", (600, 400), (0, 0, 0, 0))
        ImageDraw.Draw(im).rectangle((100, 140, 500, 250), fill=(70, 100, 150, 255))
        file = io.BytesIO()
        im.save(file, format="PNG")
        self.photo = file.getvalue()

    def test_rotate_and_trim(self):
        result = Image.open(io.BytesIO(tidy_photo(self.photo, 90)))
        self.assertEqual(result.mode, "RGBA")
        self.assertGreater(result.height, result.width)
        self.assertLess(result.width, 200)
        self.assertLess(result.height, 500)

    def test_invalid_photo(self):
        with self.assertRaises(ValueError):
            tidy_photo(b"not an image")

    def test_opaque_photo_keeps_edges(self):
        photo = Image.new("RGB", (320, 160), "white")
        file = io.BytesIO()
        photo.save(file, format="JPEG")
        output = Image.open(io.BytesIO(tidy_photo(file.getvalue(), 90)))
        self.assertEqual(output.size, (160, 320))


class OutfitTests(unittest.TestCase):
    def setUp(self):
        self.piece = {"id": 1, "x": 30, "y": 30, "width": 40, "rotation": 0}
        self.outfit = {"name": "Weekend look", "occasion": "Casual",
                       "background": "blush", "pieces": [self.piece]}

    def test_valid_outfit(self):
        name, occasion, background, pieces = validate_outfit(self.outfit)
        self.assertEqual((name, occasion, background), ("Weekend look", "Casual", "blush"))
        self.assertEqual(pieces[0][0], 1)

    def test_duplicate_item_rejected(self):
        self.outfit["pieces"].append(dict(self.piece))
        with self.assertRaises(ValueError):
            validate_outfit(self.outfit)

    def test_invalid_size_rejected(self):
        self.piece["width"] = 1000
        with self.assertRaises(ValueError):
            validate_outfit(self.outfit)

    def test_empty_canvas_rejected(self):
        self.outfit["pieces"] = []
        with self.assertRaises(ValueError):
            validate_outfit(self.outfit)


if __name__ == "__main__":
    unittest.main()
