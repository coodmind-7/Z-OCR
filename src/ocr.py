import io
import json
import os
import queue
import re
import tempfile
import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

MODEL_DIR = Path(__file__).resolve().parent.parent / "models"
MODEL_DIR.mkdir(parents=True, exist_ok=True)
os.environ["PADDLEX_HOME"] = str(MODEL_DIR)

_VL_TAG_PATTERN = re.compile(r"<[^>]*\|[^>]*>")
_VL_SELF_CLOSE_PATTERN = re.compile(r"<[a-z_][\w]*\s*/>")

_LATEX_PATTERN = re.compile(
    r"(\$\$.*?\$\$|\\\[.*?\\\]|\$[^$\n].*?[^$\n]\$|\\\(.*?\\\))",
    re.DOTALL,
)


def qimage_to_numpy(qimage: QImage) -> np.ndarray:
    w, h = qimage.width(), qimage.height()
    ptr = qimage.constBits()
    if ptr is None:
        raise ValueError("Cannot access QImage pixel data")
    arr = np.array(ptr, copy=True).reshape(h, w, 4)
    return arr[:, :, :3]


def _normalize_latex(text: str) -> str:
    text = text.strip()
    if text.startswith("$$") and text.endswith("$$"):
        text = text[2:-2]
    elif text.startswith("$") and text.endswith("$"):
        text = text[1:-1]
    elif text.startswith(r"\[") and text.endswith(r"\]"):
        text = text[2:-2]
    elif text.startswith(r"\(") and text.endswith(r"\)"):
        text = text[2:-2]

    text = re.sub(r"\s+", " ", text).strip()
    text = text.replace(r"\left.", "").replace(r"\right.", "")
    return text


def _extract_latex(markdown: str) -> str:
    blocks = [_normalize_latex(match.group(0)) for match in _LATEX_PATTERN.finditer(markdown)]
    unique = []
    for block in blocks:
        if block and block not in unique:
            unique.append(block)
    return "\n\n".join(unique)


def _md_to_plain(text: str) -> str:
    """Strip lightweight markdown formatting to produce readable plain text."""
    lines = []
    for line in text.split("\n"):
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        line = re.sub(r"__(.+?)__", r"\1", line)
        line = re.sub(r"(?<!\*)\*(?!\*)", "", line)
        line = re.sub(r"(?<!_)_(?!_)", "", line)
        line = re.sub(r"`([^`]+)`", r"\1", line)
        line = re.sub(r"~~(.+?)~~", r"\1", line)
        line = re.sub(r"^\s*[-*+]\s+", "", line)
        line = re.sub(r"^\s*\d+\.\s+", "", line)
        lines.append(line)
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _clean_markdown(text: str) -> str:
    """Strip PaddleOCR-VL internal markup tokens like <txtcircled|!>, <table|...>, <chart/>."""
    text = _VL_TAG_PATTERN.sub("", text)
    text = _VL_SELF_CLOSE_PATTERN.sub("", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse_vl_result(raw: list) -> dict:
    result: dict = {
        "type": "text",
        "plain_text": "",
        "markdown": "",
        "latex": "",
        "device": "",
    }
    if len(raw) == 0:
        return result

    item = raw[0]
    md_data = getattr(item, "markdown", None)
    if isinstance(md_data, dict):
        md = md_data.get("markdown_texts", "") or ""
    else:
        md = str(md_data or "")

    md = _clean_markdown(md)
    latex = _extract_latex(md)
    latex = _clean_markdown(latex)
    result["markdown"] = md
    result["plain_text"] = _md_to_plain(md)
    result["latex"] = latex
    if latex:
        result["type"] = "formula"
    elif md.strip():
        result["type"] = "mixed"

    return result


class VLWorker(QThread):
    progress = Signal(str, str)
    finished = Signal(str, dict)
    error = Signal(str, str)

    def __init__(self):
        super().__init__()
        self._queue: queue.Queue = queue.Queue()
        self._stop_event = threading.Event()
        self._pipeline = None
        self._device = ""

    def submit(self, record_id: str, image: np.ndarray):
        self._queue.put((record_id, image))

    def stop(self):
        self._stop_event.set()
        self._queue.put(None)

    def run(self):
        from paddleocr import PaddleOCRVL

        try:
            self._pipeline = self._create_pipeline(PaddleOCRVL)
        except Exception as e:
            self._device = ""
            self.error.emit("__worker__", f"Pipeline 创建失败: {e}")
            return

        try:
            self._warmup()
        except Exception as e:
            self._device = ""
            self.error.emit("__worker__", f"预热失败: {e}")
            try:
                self._pipeline.close()
            except Exception:
                pass
            return

        try:
            while not self._stop_event.is_set():
                try:
                    item = self._queue.get(timeout=0.5)
                except queue.Empty:
                    continue

                if item is None:
                    break

                record_id, image = item
                self.progress.emit(record_id, f"正在识别（{self._device or 'VL'}）...")
                self._predict(PaddleOCRVL, record_id, image)

        finally:
            if self._pipeline is not None:
                try:
                    self._pipeline.close()
                except Exception:
                    pass
                try:
                    import paddle

                    paddle.device.synchronize()
                    paddle.device.cuda.empty_cache()
                except Exception:
                    pass

    def _create_pipeline(self, PaddleOCRVL):
        common = dict(
            pipeline_version="v1.6",
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_layout_detection=False,
            use_chart_recognition=False,
            use_seal_recognition=False,
        )
        for device, label in [("gpu:0", "GPU"), ("gpu", "GPU")]:
            try:
                pipeline = self._instantiate_pipeline(PaddleOCRVL, device, common)
                self._device = label
                break
            except Exception:
                pipeline = None
        if pipeline is None:
            pipeline = self._instantiate_pipeline(PaddleOCRVL, "cpu", common)
            self._device = "CPU"
        return pipeline

    def _instantiate_pipeline(self, PaddleOCRVL, device: str, common: dict):
        try:
            return PaddleOCRVL(device=device, use_queues=False, **common)
        except TypeError:
            return PaddleOCRVL(device=device, **common)

    def _rebuild_cpu(self, PaddleOCRVL):
        if self._pipeline is not None:
            try:
                self._pipeline.close()
            except Exception:
                pass
        common = dict(
            pipeline_version="v1.6",
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_layout_detection=False,
            use_chart_recognition=False,
            use_seal_recognition=False,
        )
        pipeline = self._instantiate_pipeline(PaddleOCRVL, "cpu", common)
        self._device = "CPU"
        return pipeline

    def _run_predict(self, image: np.ndarray):
        try:
            return self._pipeline.predict(
                image,
                prompt_label="ocr",
                max_pixels=1003520,
                min_pixels=112896,
            )
        except TypeError:
            try:
                return self._pipeline.predict(image, prompt_label="ocr")
            except TypeError:
                return self._pipeline.predict(image)

    def _warmup(self):
        dummy = np.zeros((64, 64, 3), dtype=np.uint8) + 255
        list(self._run_predict(dummy))
        import gc
        gc.collect()
        try:
            import paddle
            paddle.device.synchronize()
            paddle.device.cuda.empty_cache()
        except Exception:
            pass

    def _predict(self, PaddleOCRVL, record_id: str, image: np.ndarray):
        try:
            raw = list(self._run_predict(image))
            result = parse_vl_result(raw)
            result["device"] = self._device
            self.finished.emit(record_id, result)
        except Exception as first_error:
            self.progress.emit(record_id, f"GPU 失败（{first_error}），正在切换 CPU...")
            try:
                self._pipeline = self._rebuild_cpu(PaddleOCRVL)
                raw = list(self._run_predict(image))
                result = parse_vl_result(raw)
                result["device"] = self._device
                self.finished.emit(record_id, result)
            except Exception as e:
                self.error.emit(record_id, f"CPU 重试也失败: {e}")


class RemoteVLWorker(QThread):
    """OCR worker that submits images to the PaddleOCR remote API."""

    JOB_URL = "https://paddleocr.aistudio-app.com/api/v2/ocr/jobs"
    POLL_INTERVAL = 3
    MAX_WAIT = 300

    progress = Signal(str, str)
    finished = Signal(str, dict)
    error = Signal(str, str)

    def __init__(self, token: str = "", model: str = "PaddleOCR-VL-1.6"):
        super().__init__()
        self._queue: queue.Queue = queue.Queue()
        self._stop_event = threading.Event()
        self._token = token
        self._model = model

    def submit(self, record_id: str, image: np.ndarray):
        self._queue.put((record_id, image))

    def stop(self):
        self._stop_event.set()
        self._queue.put(None)

    def update_credentials(self, token: str, model: str):
        self._token = token
        self._model = model

    def run(self):
        import requests

        while not self._stop_event.is_set():
            try:
                item = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue

            if item is None:
                break

            record_id, image = item
            self._process(record_id, image)

    def _process(self, record_id: str, image: np.ndarray):
        import requests

        try:
            img = Image.fromarray(image)
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            buf.seek(0)

            headers = {"Authorization": f"bearer {self._token}"}
            data = {
                "model": self._model,
                "optionalPayload": json.dumps({
                    "useDocOrientationClassify": False,
                    "useDocUnwarping": False,
                    "useChartRecognition": False,
                }),
            }

            self.progress.emit(record_id, "正在提交到远程 API...")
            resp = requests.post(
                self.JOB_URL, headers=headers, data=data,
                files={"file": ("screenshot.png", buf, "image/png")},
                timeout=30,
            )

            if resp.status_code != 200:
                self.error.emit(record_id, f"API 提交失败 ({resp.status_code}): {resp.text[:200]}")
                return

            job_id = resp.json()["data"]["jobId"]
            self.progress.emit(record_id, f"任务已提交，等待识别结果...")

            jsonl_url = self._poll_job(record_id, job_id, headers)
            if jsonl_url is None:
                return

            self.progress.emit(record_id, "正在下载结果...")
            jsonl_resp = requests.get(jsonl_url, timeout=30)
            jsonl_resp.raise_for_status()

            result = self._parse_result(jsonl_resp.text)
            result["device"] = f"API/{self._model}"
            self.finished.emit(record_id, result)

        except requests.exceptions.Timeout:
            self.error.emit(record_id, "远程 API 超时，请检查网络")
        except requests.exceptions.ConnectionError:
            self.error.emit(record_id, "无法连接远程 API，请检查网络")
        except Exception as e:
            self.error.emit(record_id, f"远程 API 错误: {e}")

    def _poll_job(self, record_id: str, job_id: str, headers: dict) -> str | None:
        import requests

        start = time.time()
        while not self._stop_event.is_set():
            if time.time() - start > self.MAX_WAIT:
                self.error.emit(record_id, "远程识别超时（超过5分钟）")
                return None

            try:
                resp = requests.get(f"{self.JOB_URL}/{job_id}", headers=headers, timeout=10)
                resp.raise_for_status()
            except requests.exceptions.RequestException as e:
                self.error.emit(record_id, f"查询状态失败: {e}")
                return None

            state = resp.json()["data"]["state"]

            if state == "done":
                return resp.json()["data"]["resultUrl"]["jsonUrl"]
            elif state == "failed":
                error_msg = resp.json()["data"].get("errorMsg", "未知错误")
                self.error.emit(record_id, f"远程识别失败: {error_msg}")
                return None
            elif state == "running":
                try:
                    total = resp.json()["data"]["extractProgress"]["totalPages"]
                    extracted = resp.json()["data"]["extractProgress"]["extractedPages"]
                    self.progress.emit(record_id, f"远程识别中... {extracted}/{total} 页")
                except KeyError:
                    self.progress.emit(record_id, "远程识别中...")

            time.sleep(self.POLL_INTERVAL)

        return None

    def _parse_result(self, jsonl_text: str) -> dict:
        lines = jsonl_text.strip().split("\n")
        md_parts = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)
            result = data.get("result", {})
            for res in result.get("layoutParsingResults", []):
                md_text = res.get("markdown", {}).get("text", "")
                if md_text:
                    md_parts.append(md_text)

        full_md = "\n\n".join(md_parts)
        full_md = _clean_markdown(full_md)
        latex = _extract_latex(full_md)
        latex = _clean_markdown(latex)

        result_type = "text"
        if latex:
            result_type = "formula"
        elif full_md.strip():
            result_type = "mixed"

        return {
            "type": result_type,
            "plain_text": _md_to_plain(full_md),
            "markdown": full_md,
            "latex": latex,
            "device": "",
        }
