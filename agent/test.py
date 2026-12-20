import sys
import threading
from time import sleep
from pathlib import Path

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

region = read_json_file(BASE_DIR / "macro_editor/ef2/region.json")



capture_jpeg = sc.capture_jpeg(sc.find_game_child(), region=region.get("GOLD_POS"))
print(im.check_gold(region.get("GOLD_POS")))

# result = image_matcher.match(capture_jpeg, "rest", threshold=0.8)

# print(f"Rest match result: {result['matched']}, confidence: {result['confidence']}")

# region = p.region["REST_TIME_POS"]

# hour, minute = im.check_rest_time(region)

# print(f"Rest time: {hour} hours, {minute} minutes")

# jpeg = sc.capture_jpeg(sc.find_game_child(), region=region)

with open("test.jpg", "wb") as f:
    f.write(capture_jpeg)





# mc.swipe(threading.Event(), threading.Event(), p.pos["스와이프"][1], p.pos["스와이프"][2], p.pos["스와이프"][3], p.pos["스와이프"][4], p.pos["스와이프"][5], p.pos["스와이프"][6])
# mc.click(threading.Event(), 0.5, 0.4)
# sleep(1)
