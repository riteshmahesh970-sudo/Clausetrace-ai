"""Read-only local inspection. Observations are review cues, never authenticity verdicts."""

import argparse
import base64
from contextlib import closing, ExitStack
import ctypes
from hashlib import sha256
import io
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageOps
import pypdfium2 as pdf
from pypdfium2 import raw

from scans import LOCK, MAX_PIXELS

LIMIT = 12 * 1024 * 1024
MAX_PAGES = 40
MAX_OBJECTS = 20000
MAX_COMPARE = 12
MAX_EDGE = 1440
MAX_PREVIEWS = 4


def note(report, title, detail, page=None, attention=True):
    report["observations"].append(dict(title=title, detail=detail, page=page, review=attention))


def safe_value(value):
    return " ".join(str(value).split())[:180]


def pdf_info(doc, data, report):
    if not len(doc):
        raise ValueError("This PDF has no pages.")
    report.update(kind="PDF", pages=len(doc), checked=0, object_count=0)
    meta = doc.get_metadata_dict()
    report["metadata"] = {k: safe_value(meta[k]) for k in
                          ("Creator", "Producer", "CreationDate", "ModDate") if meta.get(k)}
    if data.count(b"startxref") > 1:
        note(report, "Multiple revision markers",
             "Incremental saves, optimization or signing can leave extra startxref markers.")
    if raw.FPDFDoc_GetAttachmentCount(doc):
        note(report, "Embedded files", "Attachments are present. Their contents were not inspected.")
    if raw.FPDF_GetSignatureCount(doc):
        note(report, "Signature field", "PDF signatures were not validated.", attention=False)
    for i in range(min(len(doc), MAX_PAGES)):
        with closing(doc[i]) as page:
            hidden = tiny = images = 0
            annotations = raw.FPDFPage_GetAnnotCount(page)
            for obj in page.get_objects(max_depth=6):
                if report["object_count"] >= MAX_OBJECTS:
                    note(report, "Partial coverage", "Reached the object limit before finishing this page.", i + 1)
                    return
                report["object_count"] += 1
                if obj.type == raw.FPDF_PAGEOBJ_IMAGE:
                    images += 1
                if obj.type != raw.FPDF_PAGEOBJ_TEXT:
                    continue
                mode = raw.FPDFTextObj_GetTextRenderMode(obj)
                if mode in (raw.FPDF_TEXTRENDERMODE_INVISIBLE, raw.FPDF_TEXTRENDERMODE_CLIP):
                    hidden += 1
                size = ctypes.c_float()
                if raw.FPDFTextObj_GetFontSize(obj, ctypes.byref(size)) and 0 < size.value < 3:
                    tiny += 1
            if hidden:
                note(report, "Nonprinting text", f"{hidden} invisible or clip-only text objects. "
                     "A scan may include a legitimate searchable OCR layer.", i + 1)
            if tiny:
                note(report, "Small font setting", f"{tiny} text objects below 3 units. "
                     "Scaling can change their visible size.", i + 1)
            if annotations > 0:
                note(report, "Annotations", f"{annotations} annotations, which can include links or notes.",
                     i + 1, False)
            if images:
                report["image_objects"] = report.get("image_objects", 0) + images
        report["checked"] += 1
    if len(doc) > MAX_PAGES:
        note(report, "Partial coverage", f"Object checks cover the first {MAX_PAGES} pages.")


def read_source(stack, data):
    if not 0 < len(data) <= LIMIT:
        raise ValueError("Choose a nonempty PDF, PNG or JPEG up to 12 MiB per file.")
    report = dict(bytes=len(data), sha256=sha256(data).hexdigest(), observations=[])
    if data.startswith((b"\xff\xd8", b"\x89PNG\r\n\x1a\n")):
        image = stack.enter_context(Image.open(io.BytesIO(data), formats=["PNG", "JPEG"]))
        if image.width * image.height > MAX_PIXELS or max(image.size) > 32000:
            raise ValueError("Choose a smaller image up to 20 megapixels and 32,000 pixels per edge.")
        if getattr(image, "is_animated", False):
            raise ValueError("Choose a single-frame image.")
        image.load()
        exif = image.getexif()
        info = {"Software": exif.get(305) or image.info.get("Software"),
                "Camera": exif.get(272), "Date": exif.get(306)}
        report.update(kind=image.format, pages=1, checked=1, dimensions=list(image.size),
                      metadata={k: safe_value(v) for k, v in info.items() if v})
        if info["Software"]:
            note(report, "Software tag", "An editor or exporter is recorded. Routine conversion can add this tag.", 1, False)
        if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
            note(report, "Transparency", "Only the visible composite on white is compared.", 1, False)
        return report, image
    if b"%PDF-" not in data[:1024]:
        raise ValueError("File content must be a PDF, PNG or JPEG.")
    doc = stack.enter_context(closing(pdf.PdfDocument(data)))
    pdf_info(doc, data, report)
    return report, doc


def raster(source, index):
    if isinstance(source, Image.Image):
        image = ImageOps.exif_transpose(source)
        image.thumbnail((MAX_EDGE, MAX_EDGE))
        rgba = image.convert("RGBA")
        result = Image.new("RGB", rgba.size, "white")
        result.paste(rgba, mask=rgba.getchannel("A"))
        return result
    with closing(source[index]) as page:
        size = page.get_size()
        if not (0 < min(size) <= max(size) < 1_000_000):
            raise ValueError("Invalid page dimensions.")
        with closing(page.render(scale=min(2, MAX_EDGE / max(size)))) as bitmap:
            return bitmap.to_pil().convert("RGB")


def difference(a, b, preview):
    if a.size != b.size:
        return {"state": "size_changed", "sizes": [list(a.size), list(b.size)]}
    red, green, blue = ImageChops.difference(a, b).split()
    mask = ImageChops.lighter(ImageChops.lighter(red, green), blue).point(
        lambda v: 255 if v >= 24 else 0)
    bounds = mask.getbbox()
    if not bounds:
        return {"state": "below_threshold"}
    changed = mask.histogram()[255]
    result = dict(state="changed", pixels=changed, dimensions=list(b.size), bounds=list(bounds))
    if preview:
        overlay = ImageOps.colorize(b.convert("L"), "#36465a", "#ffffff")
        overlay.paste("#d51f45", (0, 0, *b.size), mask)
        overlay.thumbnail((720, 880))
        out = io.BytesIO()
        overlay.save(out, "PNG")
        result["preview"] = base64.b64encode(out.getvalue()).decode("ascii")
    return result


def inspect_files(first, second=None, *, previews=False):
    """Serialize PDFium with OCR. Keep no uploaded bytes, paths or previews in the database."""
    try:
        with LOCK, ExitStack() as stack:
            a, left = read_source(stack, first)
            result = {"sources": [a], "comparisons": [], "same_bytes": None}
            if second is None:
                return result
            b, right = read_source(stack, second)
            result["sources"].append(b)
            result["same_bytes"] = first == second
            result["page_count_changed"] = a["pages"] != b["pages"]
            count = min(a["pages"], b["pages"], MAX_COMPARE)
            result["unpaired_or_unchecked"] = [s["pages"] - count for s in (a, b)]
            remaining = MAX_PREVIEWS if previews else 0
            for i in range(count):
                delta = difference(raster(left, i), raster(right, i), remaining > 0)
                remaining -= int("preview" in delta)
                result["comparisons"].append(dict(page=i + 1, **delta))
            return result
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Cannot inspect this file. Check its format and unlock encrypted PDFs.") from exc


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("original", type=Path)
    cli.add_argument("revision", type=Path, nargs="?")
    args = cli.parse_args()
    try:
        inputs = []
        for path in (args.original, args.revision):
            if path is not None:
                with path.open("rb") as stream:
                    inputs.append(stream.read(LIMIT + 1))
        print(json.dumps(inspect_files(*inputs), indent=2))
    except (ValueError, OSError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
