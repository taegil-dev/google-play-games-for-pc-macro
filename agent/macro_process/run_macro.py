import copy
from pathlib import Path
import sys
import threading
from typing import Any
import datetime

import env_data.env_data as env
import image_match.image_match as im
import macro_click.macro_click as mc
import macro_process.restart_game as rg
import macro_process.ef2.arrow_target_macro as atm
import macro_process.ef2.rest_for_the_soul as rs


BASE_DIR = getattr(sys, "frozen", False) and Path(sys.executable).resolve().parent or Path(__file__).resolve().parent.parent

last_error = ''
state = 'idle'
macro_thread = None
macro_stop = threading.Event()
macro_lock = threading.Lock()

# 영혼의 휴식 재실행 파일 위치
target_path = None

# 이미지 템플릿
image_matcher = im.ImageMatcher()
templates_dir = BASE_DIR / "templates"

image_matcher.load_template("rebirth", templates_dir / "rebirth.jpg")
image_matcher.load_template("continue", templates_dir / "continue.jpg")
image_matcher.load_template("continue_end", templates_dir / "continue_end.jpg")
image_matcher.load_template("arrow_target", templates_dir / "arrow_target.jpg")
image_matcher.load_template("rest", templates_dir / "rest.jpg")


rest_for_the_soul_check = False


def check_remaining_rest_time(region):
    # 성 탭
    macro_stop.wait(0.5)
    mc.click(macro_stop, 0.475, 0.97, show_marker=False)

    # 신전 버튼 클릭
    macro_stop.wait(0.5)
    mc.click(macro_stop, 0.62, 0.6, show_marker=False)

    # 스와이프
    macro_stop.wait(0.5)
    mc.swipe(macro_stop, macro_stop, 0.365, 0.85, 0.365, 0.7, 0.1, 3, show_marker=False)

    macro_stop.wait(0.5)
    hour, minute = im.check_rest_time(region)

    # 성 탭
    macro_stop.wait(0.5)
    mc.click(macro_stop, 0.475, 0.97, show_marker=False)

    # 오차 대비 여유 시간 1분 추가
    return hour * 60 * 60 + (minute + 1) * 60


def rebirth():
    # 환생 버튼
    mc.click(macro_stop, 0.538, 0.47, show_marker=False)
    macro_stop.wait(5)

    # 영웅 탭
    mc.click(macro_stop, 0.344, 0.97, show_marker=False)
    macro_stop.wait(1)


def continue_game():
    # 이어하기 버튼
    mc.click(macro_stop, 0.608, 0.45, show_marker=False)
    macro_stop.wait(0.2)

    # 중앙 성
    for _ in range(18):
        mc.click(macro_stop, 0.5, 0.26, show_marker=False)


def rebirth_sequence(pos):
    # 이어하기 체크
    _continue = im.check_continue(image_matcher, pos["CONTINUE_POS"])

    # 매크로 결과에 넣을 웨이브 탐지 단, 환생창이 있을 경우 중앙 웨이브 탐지를 하지 못하므로 비교는 하지 않는다
    wave = im.check_floor(pos["WAVE_POS"], pos["WAVE_POS2"], compare=False)

    print(f'{datetime.datetime.now().strftime("%H:%M")} - ⚠️ 현재 웨이브: {wave}, 환생 감지; {_continue and "🔁 이어하기" or "❇️ 환생"}')

    macro_stop.wait(1)
    if _continue:
        continue_game()
        return False, wave
    
    rebirth()
    return True, wave


def ignore_condition(
        sequence_name: str,
        ignore: dict[str, Any], 
        pos: dict[str, tuple[float, float, float, float]]
    ) -> bool:
    if not ignore:
        return False
    
    if ignore['condition'] == 'wave':
        floor = im.check_floor(pos['WAVE_POS'], pos['WAVE_POS2'])
        if floor is None:
            return False
        
        if(ignore['type'] == 'lower' and floor < ignore['goal']):
            print(f'{datetime.datetime.now().strftime("%H:%M")} - ❌ {sequence_name} 무시; 현재 웨이브 {floor} < 목표 웨이브 {ignore["goal"]}')
            return True
        
        elif (ignore['type'] == 'higher' and floor > ignore['goal']):
            print(f'{datetime.datetime.now().strftime("%H:%M")} - ❌ {sequence_name} 무시; 현재 웨이브 {floor} > 목표 웨이브 {ignore["goal"]}')
            return True
        
    elif ignore['condition'] == 'gold':
        gold_info = im.check_gold(pos['GOLD_POS'])
        if not gold_info:
            return False
        
        gold_str = f"{gold_info['value']}{gold_info['unit']}"
        result = im.compare_gold(gold_str, ignore['goal'])
        if(ignore['type'] == 'lower'):
            if not result:
                print(f'{datetime.datetime.now().strftime("%H:%M")} - ❌ {sequence_name} 무시; 현재 골드 {gold_str} < 목표 골드 {ignore["goal"]}')
                return True
        
        elif (ignore['type'] == 'higher'):
            if result:
                print(f'{datetime.datetime.now().strftime("%H:%M")} - ❌ {sequence_name} 무시; 현재 골드 {gold_str} > 목표 골드 {ignore["goal"]}')
                return True
        
    return False

def run_sequence(shutdown, sequences, image_region):
    is_rebirth = False
    for sequence in sequences:
        if shutdown.is_set() or macro_stop.is_set():
            break

        # 재실행 감지 용 반복문
        while True:
            restart = False
            for pos in sequence.get("sequence", []):
                # 시퀀스 딜레이
                macro_stop.wait(env.SEQUENCE_DELAY)

                if shutdown.is_set() or macro_stop.is_set():
                    break

                # 게임 재실행
                if rg.restart.is_set():
                    print(f'{datetime.datetime.now().strftime("%H:%M")} - ⛔ 매크로 일시중지; 게임 재실행 중')
                    # 매크로를 잠시 멈춤
                    while rg.restart.is_set():
                        continue

                    print(f'{datetime.datetime.now().strftime("%H:%M")} - 🚥 매크로 재시작')
                    # 재실행 시 시퀀스 처음부터 다시 시작
                    restart = True
                    break

                # 환생 체크
                result = im.check_rebirth(image_matcher, image_region["REBIRTH_POS"])
                if result:
                    # 환생 시퀀스 실행
                    check = rebirth_sequence(image_region)
                    # 이어하기
                    if not check[0]:
                        continue
                    # 환생
                    is_rebirth = True
                    break


                if pos[0] == "click":
                    mc.click(
                        macro_stop,
                        pos[1], 
                        pos[2],
                        show_marker=False
                    )
                elif pos[0] == "swipe":
                    mc.swipe(
                        shutdown,
                        macro_stop,
                        pos[1], 
                        pos[2], 
                        pos[3], 
                        pos[4], 
                        pos[5], 
                        pos[6],
                        show_marker=False
                    )
                elif pos[0] == "delay":
                    macro_stop.wait(pos[1])

            # 중간에 멈출 시 다시 시작
            if restart:
                continue
            # 재실행이 아닐 시 while문 탈출
            break

    return is_rebirth


def run_macro(shutdown, macro, region):
    global rest_for_the_soul_check
    # 서로 다른 조건들을 가진 시퀀스들을 전부 실행; 단, 먼저 조건이 충족된 시퀀스만 실행, 순자적 실행
    condition_wave = copy.deepcopy(macro.get("wave", None))
    condition_gold = copy.deepcopy(macro.get("gold", None))
    condition_time = copy.deepcopy(macro.get("time", None))
    condition_custom = copy.deepcopy(macro.get("custom", None))
    condition_empty = copy.deepcopy(macro.get("empty", None))
    condition_rebirth = copy.deepcopy(macro.get("rebirth", None))
    condition_rest = copy.deepcopy(macro.get("rest", None))

    # 전부 포함이 안된다면 일반 매크로
    is_normal_macro = not any([condition_wave, condition_gold, condition_time, condition_custom, condition_empty, condition_rebirth])

    wave = 0
    is_rebirth = False
    while not shutdown.is_set() and not macro_stop.is_set():
        # 매크로 전부 실행 완료
        if not any([condition_wave, condition_gold, condition_time, condition_custom, condition_empty, condition_rebirth]):
            break

        # 매크로 딜레이
        macro_stop.wait(env.MACRO_DELAY)
        
        # 게임 재실행
        if rg.restart.is_set():
            print(f'{datetime.datetime.now().strftime("%H:%M")} - ⛔ 매크로 일시중지; 게임 재실행 중')
            while rg.restart.is_set():
                continue

            print(f'{datetime.datetime.now().strftime("%H:%M")} - 🚥 매크로 재시작')
            continue

        # 시퀀스 돌리다가 환생한 상태
        if is_rebirth:
            return wave, is_rebirth

        # 환생 체크
        result = im.check_rebirth(image_matcher, region["REBIRTH_POS"])
        if result:
            is_rebirth, wave = rebirth_sequence(region)
            # 이어하기
            if not is_rebirth:
                continue

        # 단일 매크로는 조건 매크로가 없으므로 바로 실행
        if is_normal_macro:
            is_rebirth = run_sequence(shutdown, macro, region)
            break

        # 영혼의 휴식 체크
        if condition_rest:
            if not rest_for_the_soul_check:
                rest_for_the_soul_check = True

                print(f'{datetime.datetime.now().strftime("%H:%M")} - ⛔ 영혼의 휴식 체크 중...')

                remain_time = check_remaining_rest_time(region["REST_TIME_POS"])
                rs.set_rest_for_the_soul(shutdown, macro_stop, target_path, remain_time)

            # 영혼의 휴식 중일 경우 매크로 일시중지
            if rs.rest_start.is_set():
                print(f'{datetime.datetime.now().strftime("%H:%M")} - ⛔ 매크로 일시중지; 영혼의 휴식 중')
                while rs.rest_start.is_set():
                    macro_stop.wait(10)
                    continue

                print(f'{datetime.datetime.now().strftime("%H:%M")} - 🚥 매크로 재시작')
                rest_for_the_soul_check = False
                continue

        # 웨이브 조건 체크
        if condition_wave:
            goal = condition_wave[0].get("goal", 0)
            name = condition_wave[0].get("name", "Unnamed Sequence")
            ignore = condition_wave[0].get("ignore", None)

            # 웨이브를 확인하는 절차; 상단 웨이브는 뿔피리, 엘비에 따라 숫자가 이상하게 생길 수 있으므로 중앙 웨이브랑 비교하여 한번 걸러냄
            floor = im.check_floor(region["WAVE_POS"], region["WAVE_POS2"])
            if floor:
                if floor >= goal:
                    # 실행한 시퀀스 제거
                    sequence = condition_wave.pop(0)
                    if not ignore_condition(name, ignore, region):
                        print(f'{datetime.datetime.now().strftime("%H:%M")} - 🔔 현재 웨이브 {floor} : 목표 웨이브 {goal}')
                        print(f'{datetime.datetime.now().strftime("%H:%M")} - ▶️ 시퀀스 {name} 실행')
                        is_rebirth = run_sequence(shutdown, sequence['sequence'], region)

        # 골드 조건 체크
        if condition_gold:
            goal = condition_gold[0].get("goal", "1a")
            name = condition_gold[0].get("name", "Unnamed Sequence")
            ignore = condition_gold[0].get("ignore", None)

            # 여러번 확인
            check = False
            for _ in range(2):
                # 골드는 숫자와 단위로 감지
                gold = im.check_gold(region["GOLD_POS"])
                if gold:
                    gold_str = f"{gold['value']}{gold['unit']}"

                    # 골드 비교는 문자열로 비교 "100az"
                    if im.compare_gold(gold_str, goal):
                        check = True
                    else:
                        check = False
                        break

                macro_stop.wait(0.5)

            if check:
                # 실행한 시퀀스 제거
                sequence = condition_gold.pop(0)
                if not ignore_condition(name, ignore, region):
                    print(f'{datetime.datetime.now().strftime("%H:%M")} - 🔔 현재 골드 {gold_str} : 목표 골드 {goal}')
                    print(f'{datetime.datetime.now().strftime("%H:%M")} - ▶️ 시퀀스 {sequence["name"]} 실행')
                    is_rebirth = run_sequence(shutdown, sequence['sequence'], region)

        # 시간 조건 체크
        if condition_time:
            goal = condition_time[0].get("goal", "00:00")
            name = condition_time[0].get("name", "Unnamed Sequence")
            ignore = condition_time[0].get("ignore", None)

            # (초, 분, 시)의 정수 튜플 반환
            current_time = im.check_time(region["TIMER_POS"])

            # 튜플과 문자열로 비교 00:00:00
            if im.compare_time(current_time, goal):
                # 실행한 시퀀스 제거
                sequence = condition_time.pop(0)
                if not ignore_condition(name, ignore, region):
                    print(f'{datetime.datetime.now().strftime("%H:%M")} - 🔔 현재 시간 {current_time[2] < 10 and "0" or ""}{current_time[2]}:{current_time[1] < 10 and "0" or ""}{current_time[1]}:{current_time[0] < 10 and "0" or ""}{current_time[0]} : 목표 시간 {goal}')
                    print(f'{datetime.datetime.now().strftime("%H:%M")} - ▶️ 시퀀스 {sequence["name"]} 실행')
                    is_rebirth = run_sequence(shutdown, sequence['sequence'], region)

        # 특수 목적용 매크로
        if condition_custom:
            # 실행할 함수를 넣어둠
            data = {
                "양궁": { "func": atm.auto_shoot_fast, "args": [image_matcher, macro_stop] }
            }
            
            print(f'{datetime.datetime.now().strftime("%H:%M")} - ▶️ 시퀀스 {sequence["name"]} 실행')

            # 시퀀스 이름으로 함수를 찾아서 실행
            if sequence['name'] in data:
                # 이름(args...)
                data[sequence['name']]["func"](*data[sequence['name']]["args"])
                break

        # 조건이 없는 시퀀스 실행
        if condition_empty:
            name = condition_empty[0].get("name", "Unnamed Sequence")
            ignore = condition_empty[0].get("ignore", None)

            # 실행한 시퀀스 제거
            sequence = condition_empty.pop(0)
            if not ignore_condition(name, ignore, region):
                print(f'{datetime.datetime.now().strftime("%H:%M")} - ▶️ 시퀀스 {sequence["name"]} 실행')
                is_rebirth = run_sequence(shutdown, sequence['sequence'], region)

    return wave, is_rebirth


def run_command(
        post_command_result,
        post_repeat_command,
        shutdown,
        command_id: str | None,
        macro: list[dict[str, Any]], 
        kind: str,
        is_repeat: bool, 
        region: dict[str, tuple[float, float, float, float]]
    ):
    global last_error, state, rest_for_the_soul_check

    try:
        while not shutdown.is_set() and not macro_stop.is_set():
            rest_for_the_soul_check = False
            is_rebirth = False
            wave = 0

            print(f'{datetime.datetime.now().strftime("%H:%M")} - ✅ 매크로 {macro["name"]} 실행{is_repeat and " (반복)" or ""}')

            # 매크로 실행; 실행 결과로 환생 또는 종료 시 현재 웨이브랑 환생 여부를 반환
            wave, is_rebirth = run_macro(shutdown, macro["data"], region)

            print(f'{datetime.datetime.now().strftime("%H:%M")} - ✅ 매크로 종료{is_rebirth and "; 환생 성공" or ""}')

            msg = ""
            if is_rebirth:
                diamond = im.check_diamond(region["DIAMOND_POS"])
                medal, medal_unit = im.check_medal(region["MEDAL_POS"])

                msg = f"❇️ 환생 결과 : Wave {wave} 🎖️{medal}{medal_unit} 💎{diamond}"
                print(f'{datetime.datetime.now().strftime("%H:%M")} - {msg}')

            # 매크로 실행 결과를 클라이언트로 전송
            if command_id:
                post_command_result(command_id, msg)

                # 반복 매크로의 경우 다시 실행
                if is_repeat and not shutdown.is_set() and not macro_stop.is_set():
                    post_repeat_command(kind, macro)

            elif not command_id and is_repeat:
                continue

            break

    except Exception as e:
        last_error = str(e)
        print(f'{datetime.datetime.now().strftime("%H:%M")} - ❌ 매크로 실패: {last_error}; 매크로 종료')
        macro_stop.set()

    finally:
        state = 'idle'


def start_macro(
        post_command_result, 
        post_repeat_command, 
        shutdown,
        command_id: str | None, 
        macro: list[dict[str, Any]], 
        kind: str, 
        is_repeat: bool, 
        region: dict[str, Any]
    ):
    global last_error, state, macro_thread

    last_error = ''
    macro_stop.clear()
    state = 'running'

    t = threading.Thread(target=run_command, args=(
        post_command_result, 
        post_repeat_command, 
        shutdown,
        command_id, 
        macro, 
        kind, 
        is_repeat, 
        region), daemon=True)

    with macro_lock:
        macro_thread = t

    t.start()


def stop_macro():
    global state

    macro_stop.set()
    with macro_lock:
        thread = macro_thread

    if thread and thread.is_alive():
        thread.join(timeout=2)

    state = 'idle'