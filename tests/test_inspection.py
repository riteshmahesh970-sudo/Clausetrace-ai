from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from PIL import Image, PngImagePlugin
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from inspection import inspect_files, LIMIT


def picture(value=255):
    out = BytesIO()
    im = Image.new("RGB", (80, 50), "white")
    im.putpixel((10, 12), (value, 255, 255))
    info = PngImagePlugin.PngInfo()
    info.add_text("Software", "<editor>")
    im.save(out, "PNG", pnginfo=info)
    return out.getvalue()


def page_file(hidden=False, extra=False):
    writer = PdfWriter()
    page = writer.add_blank_page(width=160, height=120)
    stream = DecodedStreamObject()
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F"): font})
    stream.set_data(b"BT /F 12 Tf 15 55 Td " + (b"3 Tr " if hidden else b"0 Tr ") + b"(Salary) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    if extra:
        writer.add_blank_page(width=160, height=120)
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


class InspectionTests(TestCase):
    def test_pdf_nonprinting_text_and_visual_delta(self):
        a, b = page_file(), page_file(True, True)
        data = inspect_files(a, b, previews=True)
        self.assertEqual(data["sources"][0]["observations"], [])
        note = data["sources"][1]["observations"][0]
        self.assertEqual((note["page"], note["title"]), (1, "Nonprinting text"))
        self.assertIn("OCR", note["detail"])
        self.assertEqual(data["unpaired_or_unchecked"], [0, 1])
        self.assertTrue(data["page_count_changed"])
        self.assertIn("preview", data["comparisons"][0])

    def test_png_region_and_metadata(self):
        r = inspect_files(picture(), picture(0))
        self.assertFalse(r["same_bytes"])
        self.assertEqual(r["sources"][0]["metadata"]["Software"], "<editor>")
        delta = r["comparisons"][0]
        self.assertEqual(delta["bounds"], [10, 12, 11, 13])
        self.assertEqual(delta["pixels"], 1)
        self.assertNotIn("preview", delta)

    def test_byte_change_without_visual_claim(self):
        for value, identical in [(255, True), (249, False)]:
            r = inspect_files(picture(), picture(value))
            self.assertEqual(r["same_bytes"], identical)
            self.assertEqual(r["comparisons"][0]["state"], "below_threshold")

    def test_rejections_and_coverage(self):
        for bad in [b"", b"not a file", b"%PDF-broken", b"x" * (LIMIT + 1)]:
            with self.assertRaises(ValueError):
                inspect_files(bad)
        with patch("inspection.MAX_PAGES", 1):
            source = inspect_files(page_file(extra=True))["sources"][0]
            self.assertEqual(source["checked"], 1)
            self.assertEqual(source["observations"][0]["title"], "Partial coverage")
        with patch("inspection.MAX_OBJECTS", 0):
            self.assertEqual(inspect_files(page_file())["sources"][0]["checked"], 0)
