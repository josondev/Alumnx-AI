"""Parse uploaded PDF or DOCX resumes to plain text."""
import io
from fastapi import UploadFile, HTTPException
import pypdf
from docx import Document as DocxDocument


async def parse_resume(file: UploadFile) -> str:
    content = await file.read()
    filename = (file.filename or "").lower()

    if filename.endswith(".pdf"):
        return _parse_pdf(content)
    elif filename.endswith(".docx"):
        return _parse_docx(content)
    else:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Upload a PDF or DOCX resume.",
        )


def _parse_pdf(content: bytes) -> str:
    reader = pypdf.PdfReader(io.BytesIO(content))
    pages = [page.extract_text() or "" for page in reader.pages]
    text = "\n".join(pages).strip()
    if not text:
        raise HTTPException(status_code=400, detail="Could not extract text from PDF.")
    return text


def _parse_docx(content: bytes) -> str:
    doc = DocxDocument(io.BytesIO(content))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    text = "\n".join(paragraphs).strip()
    if not text:
        raise HTTPException(status_code=400, detail="Could not extract text from DOCX.")
    return text
