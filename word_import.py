"""Bounded DOCX body reader. No Office app, network calls or ZIP extraction."""

from io import BytesIO
from xml.parsers import expat
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED, ZIP_STORED
import zlib

MAIN = "word/document.xml"
MAX_XML = 8 * 1024 * 1024
MAX_MEMBERS = 2048
WORD = {
    "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "http://purl.oclc.org/ooxml/wordprocessingml/main",
}


def reject_declaration(*_):
    raise ValueError("DOCX declarations and external entities are unsupported.")


def body_text(xml, max_chars, max_sections):
    """Logical sections split only at explicit Word page breaks."""
    parser = expat.ParserCreate(namespace_separator=" ")
    parser.StartDoctypeDeclHandler = reject_declaration
    parser.EntityDeclHandler = reject_declaration
    parser.ExternalEntityRefHandler = reject_declaration
    stack, output = [], []
    total = 0
    sections = 1

    def append(text):
        nonlocal total
        total += len(text)
        if total > max_chars:
            raise ValueError("Split this Word document into smaller files first.")
        output.append(text)

    def start(tag, attrs):
        nonlocal sections
        ns, _, local = tag.rpartition(" ")
        if not stack and (ns not in WORD or local != "document"):
            raise ValueError("This is not a Word document body.")
        if len(stack) >= 100:
            raise ValueError("The DOCX has too many nested elements.")
        stack.append(local if ns in WORD else "")
        if "body" not in stack:
            return
        if local in ("ins", "del", "moveFrom", "moveTo") and ns in WORD:
            raise ValueError("Resolve tracked changes in Word before comparing this file.")
        if local in ("drawing", "pict", "altChunk", "AlternateContent", "object"):
            raise ValueError("For embedded content, export a readable PDF first.")
        if ns not in WORD:
            return
        if local == "br" and attrs.get(ns + " type") == "page":
            sections += 1
            if sections > max_sections:
                raise ValueError("Too many explicit page breaks in this DOCX.")
            append("\f")
        elif local in ("br", "cr"):
            append("\n\n")
        elif local == "tab":
            append(" ")

    def end(_):
        if stack.pop() == "p" and "body" in stack:
            append("\n\n")

    def content(text):
        if stack and stack[-1] == "t" and "body" in stack:
            append(text)

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = content
    parser.Parse(xml, True)
    return "".join(output).split("\f")


def read_docx(data, max_chars, max_sections):
    try:
        with ZipFile(BytesIO(data)) as archive:
            names = archive.namelist()
            if len(names) > MAX_MEMBERS or names.count(MAIN) != 1:
                raise ValueError("Choose a DOCX with one main document and at most 2,048 entries.")
            if any(name.lower().endswith("vbaproject.bin") for name in names):
                raise ValueError("Macro-enabled documents are unsupported.")
            entry = archive.getinfo(MAIN)
            if entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED) or entry.flag_bits & 1:
                raise ValueError("Choose an unencrypted Word document with standard compression.")
            if entry.file_size > MAX_XML:
                raise ValueError("The DOCX body exceeds 8 MiB. Split the document first.")
            with archive.open(entry) as stream:
                xml = stream.read(MAX_XML + 1)
            if len(xml) > MAX_XML:
                raise ValueError("The DOCX body exceeds 8 MiB.")
        return body_text(xml, max_chars, max_sections)
    except (BadZipFile, expat.ExpatError, RuntimeError, OSError, EOFError, LookupError,
            zlib.error) as exc:
        raise ValueError("Unreadable DOCX. Try an unlocked copy or a text-based PDF.") from exc
