"""CPU OCR. Never rasterize an entire PDF at once."""

import io
import os
import threading
from contextlib import closing

import numpy as np

# Suppress initialization events before any import of ONNX Runtime or RapidOCR.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"
LOCK = threading.Lock()
MAX_SCANS = 10
MAX_PIXELS = 20_000_000
_model = None


def recognize(image):
    global _model
    if _model is None:
        import onnxruntime

        onnxruntime.disable_telemetry_events()
        from rapidocr_onnxruntime import RapidOCR

        _model = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
    image.thumbnail((1900, 1900))
    pixels = np.asarray(image.convert("RGB"))[:, :, ::-1].copy()
    rows, _ = _model(pixels)
    return "\n".join(line[1] for line in rows or [])


def read_image(data):
    from PIL import Image, ImageOps

    try:
        with LOCK, Image.open(io.BytesIO(data), formats=["PNG", "JPEG"]) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ValueError("Resize this image to at most 20 megapixels.")
            return recognize(ImageOps.exif_transpose(image))
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("OCR could not read the image. Try a high-contrast PNG or JPEG.") from exc


def read_scans(data, indices):
    import pypdfium2 as pdfium

    if len(indices) > MAX_SCANS:
        raise ValueError("More than 10 pages require OCR. Split the PDF before importing.")
    result = {}
    try:
        with LOCK, pdfium.PdfDocument(data) as pdf:
            for i in indices:
                with closing(pdf[i]) as page:
                    scale = min(2.5, 1700 / max(page.get_size()))
                    with closing(page.render(scale=scale)) as bitmap:
                        result[i] = recognize(bitmap.to_pil())
    except Exception as exc:
        raise ValueError(
            "OCR failed on a scanned page. Try an unlocked PDF or a clear image."
        ) from exc
    return result
