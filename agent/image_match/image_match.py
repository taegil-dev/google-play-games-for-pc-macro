import logging
import re
import cv2 # type: ignore
import numpy as np # type: ignore
from image_match.number_ocr import OCRService
from window_capture.screen_capture import capture_jpeg, find_game_child


ocr = OCRService()
logging.getLogger("RapidOCR").setLevel(logging.WARNING)


def parse_gold_value(text: str):
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([a-z]+)", text.strip())

    if not match:
        return None

    return {
        "value": float(match.group(1)),
        "unit": match.group(2).lower()
    }


def compare_gold(gold1: str, gold2: str) -> int:
    num1 = parse_gold_value(gold1)
    num2 = parse_gold_value(gold2)

    if num1 is None or num2 is None:
        return False
    
    # 단위 길이 비교
    if len(num1["unit"]) != len(num2["unit"]):
        return len(num1["unit"]) > len(num2["unit"])

    # 단위 알파벳 순서 비교
    if num1["unit"] != num2["unit"]:
        return num1["unit"] > num2["unit"]

    # 같은 단위일 경우 숫자 비교
    return num1["value"] >= num2["value"]


def compare_time(current: tuple[int, int, int], goal: str) -> int:
    try:
        target = goal.split(':')
        target_seconds, target_minutes, target_hours = int(target.pop()), int(target.pop()), (target and int(target.pop()) or 0)
    except (ValueError, IndexError):
        return False

    # 시간 비교
    if current[2] != target_hours:
        return current[2] > target_hours

    # 분 비교
    if current[1] != target_minutes:
        return current[1] > target_minutes
    
    # 초 비교
    return current[0] > target_seconds


def check_gold(GOLD_POS):
    # 현재 게임 화면 캡처 (JPEG bytes 반환)
    jpeg = capture_jpeg(find_game_child(), region=GOLD_POS)

    # OCR 분석
    text = ocr.recognize_jpeg(jpeg)

    gold = parse_gold_value(text)

    if gold is None:
        return None

    if gold["value"] > 1000:
        return None

    return gold


def check_diamond(DIAMOND_POS):
    # 현재 게임 화면 캡처 (JPEG bytes 반환)
    jpeg = capture_jpeg(find_game_child(), region=DIAMOND_POS)

    # OCR 분석
    text = ocr.recognize_jpeg(jpeg)

    match = re.search(r"\d+", text)
    
    if not match:
        return False

    diamond = int(match.group())

    return diamond


def check_medal(MEDAL_POS):
    # 현재 게임 화면 캡처 (JPEG bytes 반환)
    jpeg = capture_jpeg(find_game_child(), region=MEDAL_POS)

    # OCR 분석
    text = ocr.recognize_jpeg(jpeg)

    medal = parse_gold_value(text)

    if medal is None:
        return 0, ""

    return medal["value"], medal["unit"]


def check_floor(WAVE_POS, WAVE_POS2, compare=True):
    # 현재 게임 화면 캡처 (JPEG bytes 반환)
    jpeg = capture_jpeg(find_game_child(), region=WAVE_POS)
    jpeg2 = capture_jpeg(find_game_child(), region=WAVE_POS2)

    # OCR 분석
    text = ocr.recognize_jpeg(jpeg)
    text2 = ocr.recognize_jpeg(jpeg2)

    text = text.split(",")[0]

    # 숫자 추출
    match = re.search(r"\d+", text)
    match2 = re.search(r"\d+", text2)

    if not match:
        return False

    floor = int(match.group())

    if compare and match2:
        floor2 = int(match2.group())

        if floor2 < floor:
            return False

    return floor


def check_time(TIMER_POS):
    # 현재 게임 화면 캡처 (JPEG bytes 반환)
    jpeg = capture_jpeg(find_game_child(), region=TIMER_POS)

    # OCR 분석
    text = ocr.recognize_jpeg(jpeg)

    date = text.split(":")

    try:
        date = [int(d) for d in date]
    except ValueError:
        return 0, 0, 0
    
    try:
        return date.pop(), date.pop(), (date.pop() if date else 0)
    except IndexError:
        return 0, 0, 0
    

def check_rest_time(REST_TIME_POS):
    # 현재 게임 화면 캡처 (JPEG bytes 반환)
    jpeg = capture_jpeg(find_game_child(), region=REST_TIME_POS)

    # OCR 분석
    text = ocr.recognize_jpeg(jpeg)

    match = re.search(r"([0-9]{2})H\s*([0-5][0-9])M", text)

    if not match:
        return 99, 59

    return map(int, match.groups())


def check_rest(image_matcher, REST_POS):
    # 현재 게임 화면 캡처 (JPEG bytes 반환)
    jpeg = capture_jpeg(find_game_child(), region=REST_POS)

    # 이미지 매칭
    match_result = image_matcher.match(jpeg, "rest", threshold=0.95)

    return match_result["matched"]
    

def check_rebirth(image_matcher, REBIRTH_POS):
    # 현재 게임 화면 캡처 (JPEG bytes 반환)
    jpeg = capture_jpeg(find_game_child(), region=REBIRTH_POS)
    
    # 이미지 매칭
    match_result = image_matcher.match(jpeg, "rebirth", threshold=0.5)

    return match_result["matched"]


def check_continue(image_matcher, CONTINUE_POS):
    # 현재 게임 화면 캡처 (JPEG bytes 반환)
    jpeg = capture_jpeg(find_game_child(), region=CONTINUE_POS)

    # 이미지 매칭
    match_result = image_matcher.match(jpeg, "continue", threshold=0.9)

    return match_result["matched"]


def check_region(image_matcher, REGION_POS, template_name):
    # 현재 게임 화면 캡처 (JPEG bytes 반환)
    jpeg = capture_jpeg(find_game_child(), region=REGION_POS)

    if template_name == "upgrade_auto_off" or template_name == "upgrade_auto_on":
        # 이미지 특정 픽셀 색깔 비교
        image = cv2.imdecode(
            np.frombuffer(jpeg, dtype=np.uint8),
            cv2.IMREAD_COLOR
        )

        x, y = 1, 1
        b, _, r = image[y-1:y+2, x-1:x+2].mean(axis=(0, 1))

        return r - b > 20 if template_name == "upgrade_auto_on" else r - b <= 20
    else:
        # 이미지 매칭
        match_result = image_matcher.match(jpeg, template_name, threshold=0.7)

        return match_result["matched"]


class ImageMatcher:
    def __init__(self):
        self.templates = {}

    def load_template(self, name: str, path: str):
        template = cv2.imread(path, cv2.IMREAD_COLOR)

        if template is None:
            raise FileNotFoundError(path)

        self.templates[name] = template

    def match(self, jpeg: bytes, name: str, threshold=0.85):
        if name not in self.templates:
            raise ValueError(f"템플릿 없음: {name}")

        image_array = np.frombuffer(jpeg, dtype=np.uint8)
        screenshot = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

        if screenshot is None:
            raise ValueError("이미지 디코딩 실패")

        template = self.templates[name]

        th, tw = template.shape[:2]
        sh, sw = screenshot.shape[:2]

        if tw > sw or th > sh:
            return {
                "matched": False,
                "confidence": 0.0,
                "position": None
            }

        result = cv2.matchTemplate(
            screenshot,
            template,
            cv2.TM_CCOEFF_NORMED
        )

        _, max_val, _, max_loc = cv2.minMaxLoc(result)

        return {
            "matched": max_val >= threshold,
            "confidence": float(max_val),
            "position": max_loc
        }