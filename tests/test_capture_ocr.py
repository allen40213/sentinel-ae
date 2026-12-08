import io
import shutil

import pytest

from sentinel_ae.capture import Frame, FrameBuffer
from sentinel_ae.ocr import TesseractOcr


def test_frame_buffer_bounded_by_time_and_bytes(clock):
    fb = FrameBuffer(max_seconds=5, max_bytes=100, clock=clock)
    fb.push(Frame(clock.monotonic_ns(), 1, 1, b"a" * 60, "test"))
    fb.push(Frame(clock.monotonic_ns(), 1, 1, b"b" * 60, "test"))
    assert len(fb) == 1 and fb.size_bytes == 60
    clock.advance_ms(5_001)
    assert fb.latest() is None and fb.size_bytes == 0
    with pytest.raises(ValueError):
        fb.push(Frame(clock.monotonic_ns(), 1, 1, b"c" * 101, "test"))


@pytest.mark.tesseract
@pytest.mark.skipif(not shutil.which("tesseract"), reason="tesseract not installed")
def test_tesseract_ocr_text_is_evidence_not_actionable():
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (600, 120), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 40)
    except OSError:
        font = ImageFont.load_default(size=40)
    d.text((20, 30), "Record TE-1001 Submitted", fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    nodes = TesseractOcr().recognize(buf.getvalue(), scale=2.0, origin=(100, 50), display_id="d1")
    text = " ".join(n.name for n in nodes)
    assert "TE-1001" in text and "Submitted" in text
    assert all(n.actions == [] and n.source.value == "ocr" for n in nodes)
    assert all(n.bounds.x >= 100 for n in nodes)  # mapped back to logical coordinates
