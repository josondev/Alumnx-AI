"""Unit tests for the hand-rolled recursive text splitter in knowledge_base.py."""
from app.services.knowledge_base import _split_text


def test_short_text_returns_single_chunk():
    text = "Hello world."
    chunks = _split_text(text, chunk_size=800, overlap=100)
    assert len(chunks) == 1
    assert chunks[0] == "Hello world."


def test_long_text_splits_into_multiple_chunks():
    # Create a text clearly longer than chunk_size
    text = "word " * 400  # ~2000 chars
    chunks = _split_text(text, chunk_size=200, overlap=20)
    assert len(chunks) > 1


def test_overlap_carried_forward():
    # Each chunk should end with text that also starts the next chunk
    text = ("alpha beta gamma delta epsilon " * 20).strip()
    chunks = _split_text(text, chunk_size=100, overlap=20)
    for i in range(1, len(chunks)):
        # The tail of the previous chunk should appear at the start of the next
        prev_tail = chunks[i - 1][-20:]
        assert prev_tail in chunks[i], (
            f"Overlap not found.\nPrev tail: {repr(prev_tail)}\nNext chunk start: {repr(chunks[i][:40])}"
        )


def test_no_empty_chunks():
    text = "\n\n".join(["Section " + str(i) for i in range(50)])
    chunks = _split_text(text, chunk_size=100, overlap=10)
    assert all(c.strip() for c in chunks)


def test_empty_text_returns_empty_list():
    assert _split_text("", chunk_size=800, overlap=100) == []
