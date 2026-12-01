import time
import threading

import macro_process.restart_game as rg
import macro_click.macro_click as mc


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

    # 영혼의 휴식 확인 버튼
    rest_shutdown.wait(0.5)
    mc.click(rest_shutdown, 0.455, 0.35, show_marker=False)

    rest_shutdown.wait(1)


def rest_for_the_soul_loop(shutdown, macro_stop, target_path, remain_time):
    global start_time

    # 쿨타임 만큼 대기
    while not shutdown.is_set() and not macro_stop.is_set() and not rest_shutdown.is_set():
        if time.monotonic() - start_time >= remain_time:
            print("\n=== 영혼의 휴식 시간 도달 ===")
            rest_start.set()
            rest_shutdown.wait(10)
            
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
        if time.monotonic() - start_time >= REST_FOR_THE_SOUL_TIME:
            print("=== 영혼의 휴식 종료 ===")
            if rg.restart_game(target_path):
                print("=== 영혼의 휴식 완료 ===")

                rg.alt_tab()
                rest_shutdown.wait(1)
                rg.alt_tab()
                rest_shutdown.wait(1)
                rg.alt_tab()
                rest_shutdown.wait(1)
                rg.restart_init()

                end_rest_for_the_soul()
                start_time = time.monotonic()
                break
            else:
                print("=== ❌ 영혼의 휴식 실패; 게임 재실행 실패 ===")

        rest_shutdown.wait(10)


def set_rest_for_the_soul(shutdown, macro_stop, target_path, remain_time):
    global start_time
    t = threading.Thread(target=rest_for_the_soul_loop, args=(
        shutdown,
        macro_stop, 
        target_path, 
        remain_time), daemon=True)
    t.start()