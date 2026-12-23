import sys
import threading
from time import sleep
from pathlib import Path
import cv2 # type: ignore
import numpy as np # type: ignore

import json

import window_capture.screen_capture as sc
import macro_click.macro_click as mc
import image_match.image_match as im

BASE_DIR = getattr(sys, "frozen", False) and Path(sys.executable).resolve().parent or Path(__file__).resolve().parent


def read_json_file(path):
    with path.open('r', encoding='utf-8') as f:
        return json.load(f)

image_matcher = im.ImageMatcher()
templates_dir = BASE_DIR / "templates"

image_matcher.load_template("rebirth", templates_dir / "rebirth.jpg")
image_matcher.load_template("continue", templates_dir / "continue.jpg")
image_matcher.load_template("continue_end", templates_dir / "continue_end.jpg")
image_matcher.load_template("arrow_target", templates_dir / "arrow_target.jpg")
image_matcher.load_template("rest", templates_dir / "rest.jpg")
image_matcher.load_template("start_menu", templates_dir / "start_menu.jpg")

region = read_json_file(BASE_DIR / "macro_editor/ef2/region.json")

0.0422, 0.62, 0.059, 0.625

capture_jpeg = sc.capture_jpeg(sc.find_game_child(), region=(0.18, 0.588, 0.1968, 0.593))

image = cv2.imdecode(
    np.frombuffer(capture_jpeg, dtype=np.uint8),
    cv2.IMREAD_COLOR
)

x, y = 1, 1
b, g, r = image[y-1:y+2, x-1:x+2].mean(axis=(0, 1))

print(f"Blue: {b}, Green: {g}, Red: {r}")
print(r-b > 20)

# print(image_matcher.match(capture_jpeg, "upgrade_auto_on", threshold=0.9))
# print(image_matcher.match(capture_jpeg, "upgrade_auto_off", threshold=0.9))
# print(image_matcher.match(capture_jpeg, "quest_upgrade_auto_on", threshold=0.9))
# print(image_matcher.match(capture_jpeg, "quest_upgrade_auto_off", threshold=0.9))
# print(im.check_gold(region.get("GOLD_POS")))

with open("test.jpg", "wb") as f:
    f.write(capture_jpeg)
