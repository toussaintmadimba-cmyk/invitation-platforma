"""Contrôles de mise en page du modèle d'invitation 001.

Ces tests protègent deux défauts corrigés le 14/12/2026 :
- les zones cliquables RSVP de la page 4 étaient décalées d'un bouton ;
- le nom de l'invité était imprimé par-dessus le texte du fond de la page 2.
"""
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from reportlab.lib.units import mm

from platform_app.models import Guest
from platform_app.services.template_renderer import TemplateRenderer

ROOT = Path(__file__).resolve().parents[1]
STORAGE = ROOT / "storage"
TEMPLATE_DIR = STORAGE / "templates" / "template_001"
PAGE_W_MM, PAGE_H_MM = 148, 210

# Zone effacée dans page_2_blank.jpg, en mm depuis le bas de la page.
NAME_ZONE_BOTTOM_MM, NAME_ZONE_TOP_MM = 37, 75
NAME_ZONE_LEFT_MM, NAME_ZONE_RIGHT_MM = 28, 128


def load_template():
    with open(TEMPLATE_DIR / "template.json", encoding="utf-8") as file:
        return json.load(file)


def pixel_at(image, x_mm, y_mm_from_bottom):
    width, height = image.size
    x = int(x_mm / PAGE_W_MM * width)
    y = int((PAGE_H_MM - y_mm_from_bottom) / PAGE_H_MM * height)
    return image.getpixel((x, y))


class RsvpLinkZonesTests(unittest.TestCase):
    """Chaque zone cliquable doit recouvrir la pastille du bon bouton."""

    def test_each_link_covers_the_matching_button(self):
        page = load_template()["pages"][3]
        image = Image.open(TEMPLATE_DIR / page["background"]).convert("RGB")
        links = {e["action"]: e for e in page["elements"] if e["type"] == "rsvp_link"}

        def dominant(action):
            link = links[action]
            # Pastille ronde du bouton, à gauche de la zone (x ≈ 26 mm).
            r, g, b = pixel_at(image, 26, link["y_mm"] + link["h_mm"] / 2)
            return r, g, b

        r, g, b = dominant("yes")       # pastille vert foncé
        self.assertTrue(g > r and g < 80, (r, g, b))
        r, g, b = dominant("no")        # pastille bordeaux
        self.assertTrue(r > 2 * g and r < 140, (r, g, b))
        r, g, b = dominant("later")     # pastille dorée
        self.assertTrue(r > g > b and r > 100, (r, g, b))

    def test_links_do_not_overlap(self):
        links = [e for e in load_template()["pages"][3]["elements"]
                 if e["type"] == "rsvp_link"]
        spans = sorted((e["y_mm"], e["y_mm"] + e["h_mm"]) for e in links)
        for (_, top), (bottom, _) in zip(spans, spans[1:]):
            self.assertLessEqual(top, bottom)


class GuestNameLayoutTests(unittest.TestCase):
    def setUp(self):
        self.renderer = TemplateRenderer(str(STORAGE))
        page = load_template()["pages"][1]
        self.page = page
        self.label = next(e for e in page["elements"] if e.get("key") == "guest_label")
        self.table = next(e for e in page["elements"] if e.get("key") == "table_label")

    def layout(self, element, text):
        return self.renderer.layout_text_lines(
            text=text,
            font_name=element["font"],
            font_size=element["size"],
            max_width=element["max_width_mm"] * mm,
            min_font_size=element["min_size"],
            max_lines=element["max_lines"],
        )

    def assert_block_inside_name_zone(self, element, layout):
        line_height = layout.font_size * 1.2 / mm
        count = len(layout.lines)
        center = element["y_mm"]
        if not element.get("vertical_center"):
            center -= (count - 1) * line_height / 2
        top = center + (count - 1) * line_height / 2 + layout.font_size * 0.75 / mm
        bottom = center - (count - 1) * line_height / 2 - layout.font_size * 0.25 / mm
        self.assertLessEqual(top, NAME_ZONE_TOP_MM)
        self.assertGreaterEqual(bottom, NAME_ZONE_BOTTOM_MM)
        half = element["max_width_mm"] / 2
        self.assertGreaterEqual(element["x_mm"] - half, NAME_ZONE_LEFT_MM)
        self.assertLessEqual(element["x_mm"] + half, NAME_ZONE_RIGHT_MM)

    def test_short_name_keeps_full_size_on_one_line(self):
        layout = self.layout(self.label, "Madame Benita Ngete")
        self.assertEqual(layout.lines, ["Madame Benita Ngete"])
        self.assertEqual(layout.font_size, self.label["size"])
        self.assert_block_inside_name_zone(self.label, layout)

    def test_long_name_shrinks_and_wraps_within_zone(self):
        name = ("Monsieur & Madame Jean-Christophe Mbuyamba "
                "Kalonji-Tshisekedi wa Mulumba Ngoyi")
        layout = self.layout(self.label, name)
        self.assertLessEqual(len(layout.lines), self.label["max_lines"])
        self.assertEqual(" ".join(layout.lines), name)
        from reportlab.pdfbase.pdfmetrics import stringWidth
        for line in layout.lines:
            width = stringWidth(line, self.label["font"], layout.font_size)
            self.assertLessEqual(width, self.label["max_width_mm"] * mm + 0.01)
        self.assert_block_inside_name_zone(self.label, layout)

    def test_table_label_stays_inside_zone(self):
        layout = self.layout(self.table, "Table Famille de la mariée et amis proches")
        self.assertEqual(len(layout.lines), 1)
        self.assert_block_inside_name_zone(self.table, layout)

    def test_background_name_zone_is_blank(self):
        image = Image.open(TEMPLATE_DIR / self.page["background"]).convert("RGB")
        width, height = image.size
        x0 = int(30 / PAGE_W_MM * width)
        x1 = int(126 / PAGE_W_MM * width)
        y0 = int((PAGE_H_MM - NAME_ZONE_TOP_MM) / PAGE_H_MM * height)
        y1 = int((PAGE_H_MM - NAME_ZONE_BOTTOM_MM) / PAGE_H_MM * height)
        ink = sum(
            1
            for y in range(y0, y1, 3)
            for x in range(x0, x1, 3)
            if sum(image.getpixel((x, y))) / 3 < 200
        )
        self.assertEqual(ink, 0, "texte résiduel dans la zone du nom")

    def test_render_produces_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.renderer.render_invitation(
                template_id="template_001",
                variables={"guest_label": "Madame Test", "table_label": "Table 1"},
                invitation_code="code-test",
                base_public_url="https://example.test",
                pdf_path=str(Path(tmp) / "i.pdf"),
                qr_path=str(Path(tmp) / "q.png"),
            )
            data = Path(result.pdf_path).read_bytes()
        self.assertTrue(data.startswith(b"%PDF"))
        self.assertIn(b"/i/code-test/rsvp?status=yes", data)


class DisplayNameTests(unittest.TestCase):
    def test_civility_codes_become_words(self):
        cases = {
            "MME": "Madame Benita Ngete",
            "MR": "Monsieur Benita Ngete",
            "MLLE": "Mademoiselle Benita Ngete",
            "COUPLE": "Monsieur & Madame Benita Ngete",
            "": "Benita Ngete",
        }
        for code, expected in cases.items():
            guest = Guest(civility=code, full_name="Benita Ngete")
            self.assertEqual(guest.display_name, expected)


if __name__ == "__main__":
    unittest.main()
