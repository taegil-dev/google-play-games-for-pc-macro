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
image_matcher.load_template("start_menu", templates_dir / "start_menu.jpg")

region = read_json_file(BASE_DIR / "macro_editor/ef2/region.json")



capture_jpeg = sc.capture_jpeg(sc.find_game_child(), region=(0.09, 0.08, 0.91, 0.16))
print(image_matcher.match(capture_jpeg, "start_menu", threshold=0.9))
# print(im.check_gold(region.get("GOLD_POS")))

with open("test.jpg", "wb") as f:
    f.write(capture_jpeg)
