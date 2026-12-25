"""Text aus hochgeladenen Dateien. Die Datei selbst wird nirgends gespeichert."""
import base64
import binascii
import io

MAX_BYTES = 10 * 1024 * 1024
MAX_SEITEN = 200
MAX_ZEICHEN = 200_000
ENDUNGEN = (".pdf", ".txt", ".md", ".markdown")


def text_aus(name, daten_base64):
    if not name.lower().endswith(ENDUNGEN):
        raise ValueError("Nur PDF, Text (.txt) und Markdown (.md).")
    try:
        roh = base64.b64decode(daten_base64, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("Die Datei kam beschädigt an.") from None
    if len(roh) > MAX_BYTES:
        raise ValueError("Die Datei ist grösser als 10 MB.")
    text = _pdf(roh) if name.lower().endswith(".pdf") else _klartext(roh)
    text = text.replace("\r\n", "\n").strip()
    if not text:
        raise ValueError("Die Datei enthält keinen lesbaren Text (eingescannte PDF gehen nicht).")
    if len(text) > MAX_ZEICHEN:
        raise ValueError("Der Text ist zu lang. Bitte nur den nötigen Ausschnitt verwenden.")
    return text


def _klartext(roh):
    if b"\x00" in roh:
        raise ValueError("Das ist keine Textdatei.")
    try:
        return roh.decode("utf-8-sig")
    except UnicodeDecodeError:
        return roh.decode("cp1252", errors="replace")


def _pdf(roh):
    from pypdf import PdfReader  # nur für PDF nötig

    try:
        leser = PdfReader(io.BytesIO(roh))
        if leser.is_encrypted:
            raise ValueError("Die PDF ist mit einem Passwort geschützt.")
        if len(leser.pages) > MAX_SEITEN:
            raise ValueError("Die PDF hat mehr als 200 Seiten.")
        teile, laenge = [], 0
        for seite in leser.pages:
            teile.append(seite.extract_text() or "")
            laenge += len(teile[-1])
            if laenge > MAX_ZEICHEN:
                break
    except ValueError:
        raise
    except Exception:  # fremde Datei: pypdf kann auf viele Arten scheitern
        raise ValueError("Die PDF lässt sich nicht lesen.") from None
    return "\n\n".join(teile)
