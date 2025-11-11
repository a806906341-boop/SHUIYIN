import os
import cv2
import numpy as np
from PIL import Image
from typing import List, Tuple

try:
    import easyocr
except Exception:
    easyocr = None


# 需要识别并移除的AI生成标识文字（可自行扩展）
TARGET_PHRASES = [
    "豆包生成",
    "豆包",
    "SORA生成",
    "SORA",
    "即梦生成",
    "即梦",
    "Doubao",
    "Sora",
]

TARGET_PHRASES_LOWER = [p.lower() for p in TARGET_PHRASES]


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


class OCRUnavailableError(Exception):
    pass


def list_images_sorted_by_ctime(folder_path: str) -> List[str]:
    files = []
    for name in os.listdir(folder_path):
        full = os.path.join(folder_path, name)
        if os.path.isfile(full):
            ext = os.path.splitext(name)[1].lower()
            if ext in IMAGE_EXTS:
                files.append(full)
    files.sort(key=lambda p: os.path.getctime(p))
    return files


def ensure_output_folder(folder_path: str) -> str:
    parent = os.path.dirname(folder_path)
    base = os.path.basename(folder_path.rstrip("/\\"))
    out_dir = os.path.join(parent, f"{base}_AI去水印")
    os.makedirs(out_dir, exist_ok=True)
    return out_dir


def get_reader():
    if easyocr is None:
        raise OCRUnavailableError(
            "easyocr 未安装，请先安装依赖。"
        )
    # 使用中文简体和英文，CPU模式即可
    return easyocr.Reader(["ch_sim", "en"], gpu=False)


def text_matches_target(text: str) -> bool:
    t = (text or "").lower()
    for phrase in TARGET_PHRASES_LOWER:
        if phrase in t:
            return True
    return False


def build_mask_from_detections(img_shape: Tuple[int, int, int], detections: List[Tuple]) -> np.ndarray:
    # detections: list of (bbox, text, conf)
    mask = np.zeros(img_shape[:2], dtype=np.uint8)
    for det in detections:
        bbox, text, conf = det
        if text_matches_target(text):
            polygon = np.array(bbox, dtype=np.int32)
            cv2.fillPoly(mask, [polygon], 255)
    # 适当膨胀一下掩码，提升修复效果
    kernel = np.ones((3, 3), np.uint8)
    mask = cv2.dilate(mask, kernel, iterations=1)
    return mask


def inpaint_image(img: np.ndarray, mask: np.ndarray) -> np.ndarray:
    # 使用 TELEA 算法进行修复
    return cv2.inpaint(img, mask, 3, cv2.INPAINT_TELEA)


def process_folder(folder_path: str) -> dict:
    if not os.path.isdir(folder_path):
        raise FileNotFoundError("提供的路径不是文件夹或不存在")

    files = list_images_sorted_by_ctime(folder_path)
    out_dir = ensure_output_folder(folder_path)

    if len(files) == 0:
        return {
            "output_dir": out_dir,
            "processed": 0,
            "message": "文件夹内未找到图片文件",
        }

    reader = get_reader()
    processed = 0
    errors: List[str] = []

    for idx, path in enumerate(files, start=1):
        try:
            # 使用Pillow读取图片，以支持中文路径
            try:
                img_pil = Image.open(path)
                # 统一转为RGB，以处理灰度图、RGBA图等情况
                if img_pil.mode != 'RGB':
                    img_pil = img_pil.convert('RGB')
                img = np.array(img_pil)
                # Pillow的RGB转为OpenCV的BGR，以适配后续cv2操作
                img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
            except Exception as e:
                errors.append(f"无法读取图片: {os.path.basename(path)} - {e}")
                continue
            detections = reader.readtext(img)
            mask = build_mask_from_detections(img.shape, detections)
            if np.any(mask):
                cleaned = inpaint_image(img, mask)
            else:
                cleaned = img

            ext = os.path.splitext(path)[1].lower() or ".jpg"
            out_path = os.path.join(out_dir, f"{idx}{ext}")
            cv2.imwrite(out_path, cleaned)
            processed += 1
        except Exception as e:
            errors.append(f"处理失败: {os.path.basename(path)} - {e}")

    return {
        "output_dir": out_dir,
        "processed": processed,
        "errors": errors,
    }