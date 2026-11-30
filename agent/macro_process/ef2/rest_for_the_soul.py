import time
import threading

import macro_process.restart_game as rg
import macro_click.macro_click as mc
import image_match.image_match as im


REST_FOR_THE_SOUL_TIME = 60 * 60 * 4 # 4시간
REST_FOR_THE_SOUL_RESET = 60 * 60 * 8 # 8시간

rest_start = threading.Event()
rest_shutdown = threading.Event()
start_time = time.monotonic()


def end_rest_for_the_soul():
    # 카운트 다운 클릭
    for _ in range(15):
        mc.click(rest_shutdown, 0.5, 0.26, show_marker=False)

    # 휴식 종료 버튼
    rest_shutdown.wait(0.5)
    mc.click(rest_shutdown, 0.5, 0.4, show_marker=False)

    # 휴식 종료 확인 버튼
    rest_shutdown.wait(0.5)
    mc.click(rest_shutdown, 0.5, 0.45, show_marker=False)

    # 휴식 종료 확인 버튼
    rest_shutdown.wait(0.5)
    mc.click(rest_shutdown, 0.5, 0.45, show_marker=False)


def start_rest_for_the_soul():
    # 성 탭
    rest_shutdown.wait(0.5)
    mc.click(rest_shutdown, 0.475, 0.97, show_marker=False)

    # 신전 버튼 클릭
    rest_shutdown.wait(0.5)
    mc.click(rest_shutdown, 0.62, 0.6, show_marker=False)

    # 스와이프
    rest_shutdown.wait(0.5)
    mc.swipe(rest_shutdown, rest_shutdown, 0.365, 0.85, 0.365, 0.7, 0.1, 3, show_marker=False)

    # 영혼의 휴식 버튼
    rest_shutdown.wait(0.5)
    mc.click(rest_shutdown, 0.6, 0.9, show_marker=False)


def check_remaining_time(region):
    # 성 탭
    rest_shutdown.wait(0.5)
    mc.click(rest_shutdown, 0.475, 0.97, show_marker=False)

    # 신전 버튼 클릭
    rest_shutdown.wait(0.5)
    mc.click(rest_shutdown, 0.62, 0.6, show_marker=False)

    # 스와이프
    rest_shutdown.wait(0.5)
    mc.swipe(rest_shutdown, rest_shutdown, 0.365, 0.85, 0.365, 0.7, 0.1, 3, show_marker=False)

    rest_shutdown.wait(0.5)
    hour, minute = im.check_rest_time(region)

    # 성 탭
    rest_shutdown.wait(0.5)
    mc.click(rest_shutdown, 0.475, 0.97, show_marker=False)

    # 오차 대비 여유 시간 1분 추가
    return hour * 60 * 60 + (minute + 1) * 60


def check_rest_for_the_soul(image_matcher, region):
    # 성 탭
    rest_shutdown.wait(0.5)
    mc.click(rest_shutdown, 0.475, 0.97, show_marker=False)

    # 신전 버튼 클릭
    rest_shutdown.wait(0.5)
    mc.click(rest_shutdown, 0.62, 0.6, show_marker=False)

    # 스와이프
    rest_shutdown.wait(0.5)
    mc.swipe(rest_shutdown, rest_shutdown, 0.365, 0.85, 0.365, 0.7, 0.1, 3, show_marker=False)

    rest_shutdown.wait(0.5)
    result = im.check_rest(image_matcher, region)

    # 성 탭
    rest_shutdown.wait(0.5)
    mc.click(rest_shutdown, 0.475, 0.97, show_marker=False)

    return result



def rest_for_the_soul_loop(shutdown, macro_stop, target_path, image_matcher, region):
    global start_time

    while not shutdown.is_set() and not macro_stop.is_set() and not rest_shutdown.is_set():
        # 쿨타임 체크
        remain = check_remaining_time(region["REST_TIME_POS"])
        print(remain)

        # 쿨타임 만큼 대기
        while not shutdown.is_set() and not macro_stop.is_set() and not rest_shutdown.is_set():
            if time.monotonic() - start_time >= remain:
                if not check_rest_for_the_soul(image_matcher, region["REST_POS"]):
                    continue

                print("\n=== 영혼의 휴식 시간 도달 ===")
                # 영혼의 휴식 시작
                start_rest_for_the_soul()

                hwnd = rg.find_game_child()
                if hwnd:
                    rg.close_game(hwnd)
                # 시간 리셋
                start_time = time.monotonic()
                break

            rest_shutdown.wait(10)

        # 영혼의 휴식 종료까지 대기
        while not shutdown.is_set() and not macro_stop.is_set() and not rest_shutdown.is_set():
            rest_shutdown.wait(10)
            if time.monotonic() - start_time >= REST_FOR_THE_SOUL_TIME:
                print("=== 영혼의 휴식 종료 ===")
                if rg.restart_game(target_path):
                    start_time = time.monotonic()
                    print("=== 영혼의 휴식 완료 ===")
                else:
                    print("=== 영혼의 휴식 실패 ===")

            rest_shutdown.wait(1)

    print("=== 영혼의 휴식 체크 종료 ===")



def set_rest_for_the_soul(shutdown, macro_stop, target_path, image_matcher, region):
    global start_time
    t = threading.Thread(target=rest_for_the_soul_loop, args=(shutdown, macro_stop, target_path, image_matcher, region), daemon=True)
    t.start()