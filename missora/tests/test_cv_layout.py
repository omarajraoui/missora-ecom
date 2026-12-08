import io
import json
from pathlib import Path
import shutil
import os
import tempfile
import unittest
from unittest import mock

from src.cv_layout import BLOCKS, layout_template, normalize_layout, photo_center_mm


class CvLayoutTest(unittest.TestCase):
    def test_photo_slot_and_text_width_do_not_depend_on_photo_size(self):
        for position in ("left", "right"):
            for size in (2, 4):
                tex = layout_template({"photo": position, "photo_size": size})
                self.assertIn(r"\begin{minipage}[c][40mm][c]{45mm}", tex)
                self.assertIn(r"\textwidth-50mm", tex)
                self.assertIn(r"\begin{tikzpicture}[remember picture,overlay]", tex)

    def test_unknown_values_fall_back_and_every_block_appears_once(self):
        layout = normalize_layout({"photo": "top", "accent": "red; \\input{x}", "font": "comic", "columns": 2,
                                   "side": ["skills", "skills", "hack"], "main": ["experiences"]})
        self.assertEqual((layout["photo"], layout["accent"], layout["font"]), ("left", "#0F766E", "lato"))
        self.assertEqual(sorted(layout["main"] + layout["side"]), sorted(BLOCKS))
        self.assertEqual(layout["side"], ["skills"])

    def test_no_photo_leaves_no_photo_placeholder_and_two_columns_use_paracol(self):
        self.assertNotIn("<<photo_path>>", layout_template({"photo": "none"}))
        two = layout_template({"columns": 2, "side": ["skills"], "main": ["summary", "experiences"]})
        self.assertIn("\\begin{paracol}{2}", two)
        self.assertLess(two.index("<<skills>>"), two.index("\\switchcolumn"))

    def test_one_column_puts_the_side_blocks_back_in_the_main_column(self):
        layout = normalize_layout({"columns": 1, "side": ["skills"], "main": ["summary"]})
        self.assertEqual(layout["side"], [])
        self.assertIn("skills", layout["main"])


class VisualLayoutValidationTest(unittest.TestCase):
    def test_photo_offset_defaults_and_invalid_values_are_safe(self):
        zero = {"x_mm": 0, "y_mm": 0}
        self.assertEqual(normalize_layout({})["photo_offset"], zero)
        for value in (None, [], True, "bad", {"x_mm": True, "y_mm": "3"},
                      {"x_mm": float("nan"), "y_mm": float("inf")},
                      {"x_mm": r"\input{x}", "y_mm": {}}):
            layout = normalize_layout({"photo_offset": value})
            self.assertEqual(layout["photo_offset"], zero)
            self.assertEqual(normalize_layout(layout), layout)
        self.assertEqual(normalize_layout({"photo_offset": {"x_mm": 1.234}})["photo_offset"], {"x_mm": 1.23, "y_mm": 0})

    def test_photo_offsets_are_bounded_and_keep_the_whole_photo_on_a4(self):
        for photo in ("left", "right", "none"):
            for density in ("compact", "normal", "airy"):
                for size in (2, 2.9, 4):
                    for sign in (-1, 1):
                        layout = normalize_layout({"photo": photo, "density": density, "photo_size": size,
                                                   "photo_offset": {"x_mm": sign * 10 ** 400, "y_mm": sign * 10 ** 400}})
                        offset = layout["photo_offset"]
                        self.assertLessEqual(abs(offset["x_mm"]), 30)
                        self.assertLessEqual(abs(offset["y_mm"]), 20)
                        x, y = photo_center_mm(layout)
                        radius = size * 5
                        self.assertGreaterEqual(x + offset["x_mm"] - radius, 0)
                        self.assertLessEqual(x + offset["x_mm"] + radius, 210)
                        self.assertGreaterEqual(y + offset["y_mm"] - radius, 0)
                        self.assertLessEqual(y + offset["y_mm"] + radius, 297)
                        self.assertEqual(normalize_layout(layout), layout)

    def test_photo_offset_only_moves_the_overlay_and_old_layout_is_unchanged(self):
        self.assertEqual(layout_template({}), layout_template({"photo_offset": {"x_mm": 0, "y_mm": 0}}))
        tex = layout_template({"photo_offset": {"x_mm": 12.5, "y_mm": -8}})
        self.assertIn(r"\begin{scope}[xshift=12.5mm,yshift=8mm]", tex)
        self.assertIn(r"\textwidth-50mm", tex)

    def test_old_layout_is_compatible_and_normalization_is_idempotent(self):
        layout = normalize_layout({"photo": "right", "columns": 2, "side": ["skills"]})
        self.assertEqual(layout["side_ratio"], 32)
        self.assertEqual(layout["hidden"], [])
        self.assertEqual(normalize_layout(layout), layout)

    def test_new_options_are_whitelisted_and_ratio_is_bounded(self):
        for raw in ({"font": [], "photo_size": {}, "photo_shape": "evil", "heading_style": "\\input{x}",
                     "header_align": [], "side_ratio": float("nan"), "columns": True},
                    {"main": [[], {}, "experiences"], "side": [True], "titles": [], "hidden": "skills"}):
            layout = normalize_layout(raw)
            self.assertEqual(layout["photo_size"], 2.9)
            self.assertEqual(layout["heading_style"], "underline")
            self.assertEqual(layout["side_ratio"], 32)
            self.assertIn("experiences", layout["main"])
        for value, expected in [(-12, 28), (41, 40), (35.5, 35.5), (True, 32), ("40", 32), (float("inf"), 32), (10 ** 400, 40)]:
            self.assertEqual(normalize_layout({"side_ratio": value})["side_ratio"], expected)

    def test_continuous_photo_sizes_and_legacy_values(self):
        for value, expected in [("S", 2.2), ("M", 2.9), ("L", 3.4), (2, 2.0), (4.0, 4.0),
                                (2.74, 2.7), (2.78, 2.8), (-1, 2.0), (5, 4.0), (10 ** 400, 4.0),
                                (True, 2.9), (None, 2.9), ("3.1", 2.9), ({}, 2.9), ([], 2.9),
                                (float("nan"), 2.9), (float("inf"), 2.9), (float("-inf"), 2.9)]:
            with self.subTest(value=value):
                layout = normalize_layout({"photo_size": value})
                self.assertEqual(layout["photo_size"], expected)
                self.assertEqual(normalize_layout(layout), layout)
                self.assertIn(f"width={expected}cm", layout_template(layout))

    def test_titles_are_bounded_plain_text_and_escaped_at_the_latex_boundary(self):
        from src.compiler import _escape_latex
        title = r"A&B_%$#{}~^ \input{x} \write18{x}"
        layout = normalize_layout({"titles": {"summary": title, "skills": "x" * 80, "languages": "\n\x00  ", "unknown": "bad", "education": 12}})
        self.assertEqual(layout["titles"]["summary"], title)
        self.assertEqual(len(layout["titles"]["skills"]), 40)
        self.assertNotIn("languages", layout["titles"])
        self.assertNotIn("education", layout["titles"])
        self.assertNotIn("unknown", layout["titles"])
        self.assertEqual(normalize_layout(layout), layout)
        tex = layout_template(layout)
        self.assertIn(_escape_latex(title), tex)
        self.assertNotIn(r"\input{x}", tex)
        self.assertNotIn(r"\write18{x}", tex)
        self.assertNotIn(r"\section{<<skills>>}", layout_template({"titles": {"summary": "<<skills>>"}}))

    def test_hidden_blocks_are_omitted_but_experiences_are_required(self):
        layout = normalize_layout({"hidden": list(BLOCKS), "columns": 2, "side": ["experiences"]})
        self.assertNotIn("experiences", layout["hidden"])
        tex = layout_template(layout)
        self.assertIn("<<experiences>>", tex)
        for block in BLOCKS:
            if block != "experiences":
                self.assertNotIn(f"<<{block}>>", tex)
        self.assertEqual(sorted(layout["main"] + layout["side"]), sorted(BLOCKS))

    def test_templates_use_photo_shape_size_ratio_and_heading_alignment(self):
        tex = layout_template({"columns": 2, "side_ratio": 40, "photo_size": "L", "photo_shape": "square",
                               "heading_style": "band", "header_align": "center"})
        self.assertIn(r"\columnratio{0.4}", tex)
        self.assertIn("rectangle", tex)
        self.assertIn("width=3.4cm", tex)
        self.assertIn(r"\centering", tex)
        self.assertIn(r"{\cvband}", tex)


class VisualLayoutApiTest(unittest.TestCase):
    def test_save_reload_and_reapply_keep_titles_plain_and_master_safe(self):
        import server
        title = r"R&D \input{x} #1"
        raw = {"columns": 2, "main": ["summary"], "side": ["experiences", "skills"],
               "hidden": ["experiences", "skills"], "titles": {"summary": title},
               "photo_size": "L", "photo_shape": "square", "photo_offset": {"x_mm": -13, "y_mm": 9}, "side_ratio": 40,
               "heading_style": "band", "header_align": "center"}
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(server, "SUPABASE_URL", ""), \
                mock.patch.object(server, "_templates_dir", return_value=folder):
            client = server.app.test_client()
            first = client.put("/api/templates", json={"cv_layout": raw, "cv_active": "layout"})
            self.assertEqual(first.status_code, 200)
            stored = client.get("/api/templates").get_json()
            self.assertEqual(stored["cv_active"], "layout")
            self.assertEqual(stored["cv_layout"], normalize_layout(raw))
            self.assertEqual(stored["cv_layout"]["titles"]["summary"], title)
            source = Path(folder, "cv_master.tex").read_text()
            self.assertIn("<<experiences>>", source)
            self.assertNotIn("<<skills>>", source)
            self.assertNotIn(r"\input{x}", source)
            again = client.put("/api/templates", json={"cv_layout": stored["cv_layout"], "cv_active": "layout"})
            self.assertEqual(again.status_code, 200)
            self.assertEqual(Path(folder, "cv_master.tex").read_text(), source)


class VisualLayoutCompilationTest(unittest.TestCase):
    def test_representative_matrix_produces_real_pdfs(self):
        from src.compiler import compile_cv
        self.assertIsNotNone(shutil.which("pdflatex"), "pdflatex requis pour vérifier les mises en page")
        truth = json.loads(Path("data/truth.json").read_text())
        adapted = {"experiences": [{"id": exp["id"], "bullets": exp["bullets_pool"]["tech"][:3]}
                                   for exp in truth["experiences"]]}
        fonts = ["lato", "roboto", "sourcesanspro", "opensans", "raleway", "lato"]
        with tempfile.TemporaryDirectory() as folder:
            for index, (photo, columns) in enumerate((p, c) for p in ("left", "right", "none") for c in (1, 2)):
                with self.subTest(photo=photo, columns=columns, font=fonts[index]):
                    templates = Path(folder) / str(index) / "templates"
                    templates.mkdir(parents=True)
                    # Also exercise hostile titles, hidden blocks and both extremes of the sidebar.
                    layout = {"photo": photo, "columns": columns, "font": fonts[index],
                              "side": ["skills", "experiences"] if index == 3 else ["skills", "education", "languages"],
                              "main": ["summary", "education", "languages"] if index == 3 else ["summary", "experiences"],
                              "heading_style": ["underline", "band", "simple"][index % 3],
                              "photo_size": [2.0, 4.0, "L"][index % 3],
                              "photo_shape": "square" if index % 2 else "round",
                              "side_ratio": 28 if index % 2 else 40,
                              "density": ["compact", "normal", "airy"][index % 3],
                              "header_align": "center" if index % 2 else "left",
                              "hidden": ["languages"] if index % 2 else [],
                              "titles": {"summary": r"R&D \input{x} 100%_#{}$~^"}}
                    (templates / "cv_master.tex").write_text(layout_template(layout))
                    if photo != "none":
                        shutil.copyfile("templates/profile_photo.png", templates / "profile_photo.png")
                    pdf = Path(compile_cv(truth, {"track": "tech", "title_suggestion": "", "keywords": ["React", "Java"]},
                                          adapted, str(templates.parent / "out"), templates_dir=str(templates)))
                    self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))
                    self.assertGreater(pdf.stat().st_size, 1000)
                    source = pdf.with_suffix(".tex").read_text()
                    self.assertNotIn(r"\input{x}", source)
                    self.assertNotIn("<<", source)
                    if index % 2:
                        self.assertNotIn("\\section{Langues}", source)


class PhotoUploadTest(unittest.TestCase):
    def test_photo_is_checked_cropped_and_stored_as_png(self):
        import server
        from PIL import Image
        buffer = io.BytesIO()
        Image.new("RGB", (800, 400), "red").save(buffer, format="JPEG")
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(server, "SUPABASE_URL", ""), \
                mock.patch.object(server, "_templates_dir", return_value=folder):
            client = server.app.test_client()
            bad = client.post("/api/templates/photo", data={"photo": (io.BytesIO(b"not an image"), "x.png")})
            self.assertEqual(bad.status_code, 400)
            good = client.post("/api/templates/photo", data={"photo": (io.BytesIO(buffer.getvalue()), "me.jpg")})
            self.assertEqual(good.status_code, 200)
            with Image.open(os.path.join(folder, "profile_photo.png")) as image:
                self.assertEqual(image.size, (600, 600))


class PhotoCropTest(unittest.TestCase):
    def setUp(self):
        import server
        self.server = server
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.auth = mock.patch.object(server, "SUPABASE_URL", "")
        self.templates = mock.patch.object(server, "_templates_dir", return_value=self.folder.name)
        self.auth.start()
        self.templates.start()
        self.addCleanup(self.auth.stop)
        self.addCleanup(self.templates.stop)
        self.client = server.app.test_client()
        self.path = Path(self.folder.name)

    def upload(self, crop=None, size=(800, 400)):
        from PIL import Image, PngImagePlugin
        image = Image.new("RGB", size, "red")
        image.paste("blue", (size[0] // 2, 0, size[0], size[1]))
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("Comment", "must be removed")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG", pnginfo=metadata)
        data = {"photo": (io.BytesIO(buffer.getvalue()), "photo.png")}
        if crop is not None:
            data["crop"] = json.dumps(crop)
        return self.client.post("/api/templates/photo", data=data)

    def test_original_preserved_recrop_uses_it_and_output_is_square(self):
        from PIL import Image
        self.assertEqual(self.upload({"x": 0.5, "y": 0, "size": 1}).status_code, 200)
        original_path = self.path / "profile_photo_original.png"
        original = original_path.read_bytes()
        with Image.open(original_path) as image:
            self.assertEqual(image.size, (800, 400))
            self.assertEqual(image.info, {})
        with Image.open(self.path / "profile_photo.png") as image:
            self.assertEqual(image.size, (600, 600))
            self.assertEqual(image.getpixel((300, 300)), (0, 0, 255))
            self.assertEqual(image.info, {})
        for _ in range(2):
            response = self.client.post("/api/templates/photo/crop", json={"x": 0, "y": 0, "size": 1})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(original_path.read_bytes(), original)
            with Image.open(self.path / "profile_photo.png") as image:
                self.assertEqual(image.size, (600, 600))
                self.assertEqual(image.getpixel((300, 300)), (255, 0, 0))
        response = self.client.get("/api/templates/photo/original")
        self.assertEqual(response.data, original)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        response.close()

    def test_large_original_is_downscaled_and_exif_orientation_is_applied(self):
        from PIL import Image
        self.assertEqual(self.upload(size=(4000, 2400)).status_code, 200)
        with Image.open(self.path / "profile_photo_original.png") as image:
            self.assertEqual(image.size, (2000, 1200))
        self.assertEqual(self.upload({"x": 1 - 4001 / 6000, "y": 0, "size": 1}, size=(6000, 4001)).status_code, 200)
        image = Image.new("RGB", (800, 400), "red")
        exif = image.getexif()
        exif[274] = 6
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", exif=exif)
        response = self.client.post("/api/templates/photo", data={"photo": (io.BytesIO(buffer.getvalue()), "rotated.jpg")})
        self.assertEqual(response.status_code, 200)
        with Image.open(self.path / "profile_photo_original.png") as original:
            self.assertEqual(original.size, (400, 800))
            self.assertEqual(original.info, {})

    def test_invalid_crop_values_are_rejected_without_changing_files(self):
        self.assertEqual(self.upload().status_code, 200)
        original = (self.path / "profile_photo_original.png").read_bytes()
        cropped = (self.path / "profile_photo.png").read_bytes()
        cases = [{}, [], False, "bad", {"x": 0, "y": 0},
                 {"x": 0.51, "y": 0, "size": 1}, {"x": 0, "y": 0.01, "size": 1}]
        for key in ("x", "y", "size"):
            for value in (-0.1, 1.1, True, None, "0.2", [], {}, float("nan"), float("inf"), float("-inf")):
                cases.append({"x": 0, "y": 0, "size": 1, key: value})
        cases.append({"x": 0, "y": 0, "size": 0})
        for crop in cases:
            with self.subTest(crop=crop):
                self.assertEqual(self.client.post("/api/templates/photo/crop", json=crop).status_code, 400)
                self.assertEqual(self.upload(crop).status_code, 400)
                self.assertEqual((self.path / "profile_photo_original.png").read_bytes(), original)
                self.assertEqual((self.path / "profile_photo.png").read_bytes(), cropped)
        response = self.client.post("/api/templates/photo", data={"photo": (io.BytesIO(cropped), "x.png"), "crop": "null"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.post("/api/templates/photo/crop", json=None).status_code, 400)

    def test_boundary_crops_and_portrait_work(self):
        from PIL import Image
        for dimensions, crop in [((800, 400), {"x": 0.75, "y": 0.5, "size": 0.5}),
                                 ((400, 800), {"x": 0.5, "y": 0.75, "size": 0.5}),
                                 ((500, 500), {"x": 0, "y": 0, "size": 1})]:
            self.assertEqual(self.upload(crop, dimensions).status_code, 200)
            with Image.open(self.path / "profile_photo.png") as image:
                self.assertEqual(image.size, (600, 600))

    def test_legacy_photo_is_available_and_becomes_original_on_recrop(self):
        from PIL import Image, PngImagePlugin
        self.assertEqual(self.client.get("/api/templates/photo/original").status_code, 404)
        self.assertEqual(self.client.post("/api/templates/photo/crop", json={"x": 0, "y": 0, "size": 1}).status_code, 404)
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("Comment", "legacy metadata")
        Image.new("RGB", (600, 600), "red").save(self.path / "profile_photo.png", pnginfo=metadata)
        response = self.client.get("/api/templates/photo/original")
        self.assertEqual(response.status_code, 200)
        response.close()
        self.assertEqual(self.client.post("/api/templates/photo/crop", json={"x": 0, "y": 0, "size": 1}).status_code, 200)
        self.assertTrue((self.path / "profile_photo_original.png").is_file())
        with Image.open(self.path / "profile_photo_original.png") as image:
            self.assertEqual(image.info, {})


class LayoutPreviewPagesTest(unittest.TestCase):
    def test_rendered_title_and_first_section_stay_fixed_when_photo_grows(self):
        from src.compiler import compile_cv
        from PIL import Image, ImageChops
        import pypdfium2 as pdfium
        truth = json.loads(Path("data/truth.json").read_text())
        with tempfile.TemporaryDirectory() as folder:
            templates = Path(folder, "templates")
            templates.mkdir()
            Image.new("RGB", (600, 600), "red").save(templates / "profile_photo.png")
            for position in ("left", "right"):
                boxes = []
                for size, offset in ((2, {"x_mm": 0, "y_mm": 0}), (4, {"x_mm": 0, "y_mm": 0}),
                                     (4, {"x_mm": 7, "y_mm": 8})):
                    (templates / "cv_master.tex").write_text(layout_template({"photo": position, "photo_size": size, "photo_offset": offset}))
                    path = compile_cv(truth, {"track": "tech", "keywords": ["React"]}, {"experiences": []},
                                      str(Path(folder, f"{position}-{size}")), templates_dir=str(templates))
                    with pdfium.PdfDocument(path) as doc:
                        page = doc[0]
                        text = page.get_textpage()
                        try:
                            content = text.get_text_range()
                            found = []
                            for needle in (truth["profile"]["name"], "Développeur", "Profil"):
                                index = content.find(needle)
                                self.assertGreaterEqual(index, 0, needle)
                                found.append(text.get_charbox(index))
                            boxes.append(found)
                            # The overlay really renders at the requested size (72 dpi).
                            bitmap = page.render(scale=1)
                            pixels = bitmap.to_pil().convert("RGB")
                            r, g, b = pixels.split()
                            red = ImageChops.multiply(r.point(lambda v: 255 if v > 240 else 0),
                                                     ImageChops.multiply(g.point(lambda v: 255 if v < 10 else 0),
                                                                         b.point(lambda v: 255 if v < 10 else 0))).getbbox()
                            self.assertIsNotNone(red)
                            left, top, right, bottom = red
                            width = right - left
                            self.assertAlmostEqual(width, size * 72 / 2.54, delta=2)
                            center_x, center_y = photo_center_mm(normalize_layout({"photo": position}))
                            actual_x = (right + left) / 2
                            actual_y = (bottom + top) / 2
                            self.assertAlmostEqual(actual_x, (center_x + offset["x_mm"]) * 72 / 25.4, delta=1)
                            self.assertAlmostEqual(actual_y, (center_y + offset["y_mm"]) * 72 / 25.4, delta=1)
                            bitmap.close()
                        finally:
                            text.close()
                            page.close()
                for other in boxes[1:]:
                    for small, large in zip(boxes[0], other):
                        for before, after in zip(small, large):
                            self.assertAlmostEqual(before, after, places=3)

    def test_preview_reports_actual_pdf_pages_and_does_not_save_layout(self):
        import server
        from pypdf import PdfWriter, PdfReader
        truth = {"experiences": [], "summaries": {}}
        for count in (1, 2):
            with self.subTest(pages=count), tempfile.TemporaryDirectory() as folder:
                path = Path(folder, "source.pdf")
                writer = PdfWriter()
                for _ in range(count):
                    writer.add_blank_page(width=595, height=842)
                with path.open("wb") as output:
                    writer.write(output)
                with mock.patch.object(server, "SUPABASE_URL", ""), mock.patch.object(server, "_templates_dir", return_value=folder), \
                        mock.patch("src.generator.load_truth", return_value=truth), mock.patch("src.compiler.compile_cv", return_value=str(path)):
                    response = server.app.test_client().post("/api/templates/layout/preview", json={"cv_layout": {"photo": "none"}})
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.headers["X-Pages"], str(count))
                    self.assertEqual(len(PdfReader(io.BytesIO(response.data)).pages), count)
                    self.assertEqual(response.mimetype, "application/pdf")
                    self.assertEqual(list(Path(folder).iterdir()), [path])
                    response.close()

    def test_real_preview_has_page_header_and_leaves_templates_unchanged(self):
        import server
        from PIL import Image
        from pypdf import PdfReader
        truth = json.loads(Path("data/truth.json").read_text())
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(server, "SUPABASE_URL", ""), \
                mock.patch.object(server, "_templates_dir", return_value=folder), \
                mock.patch("src.generator.load_truth", return_value=truth):
            photo = Path(folder, "profile_photo.png")
            Image.new("RGB", (600, 600), "red").save(photo)
            response = server.app.test_client().post("/api/templates/layout/preview", json={"cv_layout": {"photo_size": 4.0}})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(int(response.headers["X-Pages"]), len(PdfReader(io.BytesIO(response.data)).pages))
            self.assertEqual(list(Path(folder).iterdir()), [photo])
            response.close()


if __name__ == "__main__":
    unittest.main()
