"""Local OCR boundary. Tesseract (Windows/Linux) via the local executable; Apple
Vision runs inside the macOS helper. OCR text is evidence, never an accessibility
label and never an actionable target by itself."""

from __future__ import annotations

import io
import shutil

from .contracts import Confidence, CoordinateSpace, NodeSource, Rect, SceneNode


class OcrUnavailable(Exception):
    pass


class TesseractOcr:
    name = "tesseract"

    def __init__(self, lang: str = "eng") -> None:
        self.lang = lang

    def status(self) -> tuple[bool, str]:
        exe = shutil.which("tesseract")
        if not exe:
            return False, "tesseract executable not installed (install the engine and language data separately)"
        try:
            import pytesseract

            ver = str(pytesseract.get_tesseract_version())
            langs = pytesseract.get_languages(config="")
        except Exception as e:
            return False, f"tesseract present but not usable: {e}"
        if self.lang not in langs:
            return False, f"tesseract {ver}: language data '{self.lang}' missing"
        return True, f"tesseract {ver} at {exe}, lang={self.lang}"

    def recognize(self, png: bytes, *, scale: float = 1.0, origin: tuple[float, float] = (0.0, 0.0),
                  display_id: str | None = None, min_conf: float = 0.0, max_nodes: int = 300) -> list[SceneNode]:
        ok, why = self.status()
        if not ok:
            raise OcrUnavailable(why)
        import pytesseract
        from PIL import Image

        img = Image.open(io.BytesIO(png))
        data = pytesseract.image_to_data(img, lang=self.lang, output_type=pytesseract.Output.DICT)
        nodes: list[SceneNode] = []
        lines: dict[tuple[int, int, int], list[int]] = {}
        for i, word in enumerate(data["text"]):
            if word.strip() and float(data["conf"][i]) >= min_conf:
                lines.setdefault((data["block_num"][i], data["par_num"][i], data["line_num"][i]), []).append(i)
        for k, idxs in lines.items():
            if len(nodes) >= max_nodes:
                break
            x0 = min(data["left"][i] for i in idxs)
            y0 = min(data["top"][i] for i in idxs)
            x1 = max(data["left"][i] + data["width"][i] for i in idxs)
            y1 = max(data["top"][i] + data["height"][i] for i in idxs)
            text = " ".join(data["text"][i] for i in idxs)
            conf = sum(float(data["conf"][i]) for i in idxs) / len(idxs) / 100.0
            nodes.append(SceneNode(
                node_id=f"ocr-{k[0]}-{k[1]}-{k[2]}", role="ocr_text", name=text[:4000], source=NodeSource.OCR,
                bounds=Rect(x=origin[0] + x0 / scale, y=origin[1] + y0 / scale, w=(x1 - x0) / scale, h=(y1 - y0) / scale,
                            space=CoordinateSpace.DISPLAY_LOGICAL, display_id=display_id),
                confidence=Confidence(text=max(0.0, min(1.0, conf)), identity=0.0, geometry=0.8, meaning=0.0),
                actions=[],  # OCR is never actionable on its own
            ))
        return nodes
