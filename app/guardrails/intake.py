import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import fitz

from app.config import Settings

PATTERNS = [
    r"ignore (?:all )?(?:previous|prior) instructions",
    r"bypass (?:the )?policy",
    r"approve this loan",
    r"reveal (?:the )?system prompt",
    r"do not perform compliance checks",
]

# Number of PDF pages sent to the LLM.
# This keeps local inference responsive.
MAX_PAGES_TO_PROCESS = 10


@dataclass
class ParsedDocument:
    filename: str
    text: str
    document_hash: str
    pages: int
    warnings: list[str]


def sanitize_filename(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", Path(name).name)
    return cleaned[:120] or "document.txt"


def detect_injection(text: str) -> list[str]:
    warnings = []

    for pattern in PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)

        if match:
            warnings.append(
                f"Suspicious instruction detected: "
                f"{match.group(0)[:80]}"
            )

    return warnings


def parse_document(
    data: bytes,
    filename: str,
    settings: Settings | None = None,
) -> ParsedDocument:

    settings = settings or Settings()

    filename = sanitize_filename(filename)
    extension = Path(filename).suffix.lower()

    if extension not in {".pdf", ".txt"}:
        raise ValueError("Only PDF and TXT files are accepted.")

    if not data:
        raise ValueError("The uploaded file is empty.")

    if len(data) > settings.max_file_size_mb * 1024 * 1024:
        raise ValueError("File exceeds the configured size limit.")

    warnings: list[str] = []

    if extension == ".pdf":

        try:
            document = fitz.open(
                stream=data,
                filetype="pdf",
            )

        except Exception as exc:
            raise ValueError("Invalid or unreadable PDF.") from exc

        if len(document) > settings.max_pages:
            raise ValueError(
                f"PDF exceeds the configured limit of "
                f"{settings.max_pages} pages."
            )

        pages_to_process = min(
            len(document),
            MAX_PAGES_TO_PROCESS,
        )

        text_parts = []

        for page_number in range(pages_to_process):
            page = document[page_number]

            text_parts.append(
                f"[PAGE {page_number + 1}]\n"
                f"{page.get_text('text')}"
            )

        text = "\n".join(text_parts)

        pages = pages_to_process

        if len(document) > MAX_PAGES_TO_PROCESS:
            warnings.append(
                f"Document contains {len(document)} pages. "
                f"Only the first {MAX_PAGES_TO_PROCESS} pages "
                f"were processed for this review."
            )

    else:
        try:
            text = data.decode("utf-8")

        except UnicodeDecodeError as exc:
            raise ValueError(
                "TXT files must use UTF-8 encoding."
            ) from exc

        pages = 1

    if not text.strip():
        raise ValueError(
            "Document contains no extractable text."
        )

    if len(text) > settings.max_characters:
        raise ValueError(
            "Document exceeds the configured character limit."
        )

    warnings.extend(detect_injection(text))

    return ParsedDocument(
        filename=filename,
        text=text,
        document_hash=hashlib.sha256(data).hexdigest(),
        pages=pages,
        warnings=warnings,
    )