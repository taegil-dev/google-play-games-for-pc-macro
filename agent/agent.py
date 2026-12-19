from __future__ import annotations
import ctypes
import importlib
import json
import logging
import os
import msvcrt
import signal
import subprocess
import sys
import threading
import time
from typing import Any
from Lib.pathlib import Path
import datetime
import httpx
from supabase import create_client

import env_data.env_data as env
import macro_click.macro_click as mc
from window_capture.screen_uploader import start_screen_thread
from macro_process import run_macro as rm, restart_game as rg
from updater import check_update as cu
from macro_editor.ef2 import pos as p


BASE_DIR = getattr(sys, "frozen", False) and Path(sys.executable).resolve().parent or Path(__file__).resolve().parent

shutdown = threading.Event()

supabase = create_client(
    env.SUPABASE_URL,
    env.SUPABASE_ANON_KEY
)

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')


def load_data():
    data_path = BASE_DIR / "macro_editor" / "ef2" / "data.json"
    pos_path = BASE_DIR / "macro_editor" / "ef2" / "pos.json"
    region_path = BASE_DIR / "macro_editor" / "ef2" / "region.json"

    with data_path.open('r', encoding='utf-8') as f:
        data = json.load(f)

    with pos_path.open('r', encoding='utf-8') as f:
        pos = json.load(f)

    with region_path.open('r', encoding='utf-8') as f:
        region = json.load(f)

    return {
        "data": data,
        "pos": pos,
        "region": region
    }


def select_yes_no() -> bool:
    options = ["yes", "no"]
    selected = 0

    while True:
        print(
            "\r\033[2K  " + "    ".join(
                f"\033[4m{option}\033[0m" if i == selected else option
                for i, option in enumerate(options)
            ),
            end="",
            flush=True
        )

        key = msvcrt.getch()

        if key in (b"\x00", b"\xe0"):
            key = msvcrt.getch()

            if key == b"K":  # 왼쪽
                selected = (selected - 1) % len(options)

            elif key == b"M":  # 오른쪽
                selected = (selected + 1) % len(options)

        elif key == b"\r":
            print("\r\033[2K", end="", flush=True)
            break

    return options[selected] == "yes"


def get_access_token():
    session = supabase.auth.get_session()

    if session is None:
        auth = supabase.auth.sign_in_with_password({
            "email": env.SUPABASE_EMAIL,
            "password": env.SUPABASE_PASSWORD
        })
        session = auth.session

    if session is None:
        raise RuntimeError("Supabase 인증 실패")

    return session.access_token


def post_repeat_command(kind: str, macro: dict[str, Any]):
    access_token = get_access_token()
    server_headers = {'Authorization': f'Bearer {access_token}'}
    with httpx.Client(base_url=env.CLIENT_URL+'/', headers=server_headers, timeout=10) as client:
        try:
            ack = client.post('api/dashboard/commands', 
                    json={"type": kind, "payload": {"name": macro["name"], "repeat": True}})
            ack.raise_for_status()
        except Exception as e:
            print(f'Error occurred while sending repeat command: {e}')


def post_command_result(command_id: str, msg: str):
    client_headers = {'Authorization': f'Bearer {env.DEVICE_TOKEN}', 'X-Device-ID': env.DEVICE}
    with httpx.Client(base_url=env.CLIENT_URL+'/api/agent', headers=client_headers, timeout=10) as client:
        try:
            result = {'status': 'done', 'error': msg}
            ack = client.post(f'commands/{command_id}/ack', json=result)
            ack.raise_for_status()
        except Exception as e:
            print(f'Error occurred while sending ack: {e}')


def execute(command: dict[str, Any], command_id: str):
    kind = command['type'].upper()
    p = command.get('payload') or {}
    if kind == 'STOP':
        rm.stop_macro()
        
        print(f'{datetime.datetime.now().strftime("%H:%M")} - ⛔ 매크로 중지')

    elif kind == 'CLICK':
        rm.stop_macro()

        print(f'{datetime.datetime.now().strftime("%H:%M")} - CLICK command executed')

        mc.click(rm.macro_stop, float(p['x']), float(p['y']))

    elif kind == 'SWIPE':
        rm.stop_macro()

        print(f'{datetime.datetime.now().strftime("%H:%M")} - SWIPE command executed')

        mc.swipe(
            shutdown,
            rm.macro_stop,
            float(p['start_x']), 
            float(p['start_y']), 
            float(p['end_x']), 
            float(p['end_y'])
        )

    elif kind == 'RUN_MACRO' or kind == 'RUN_MULTI_MACRO':
        rm.stop_macro()

        macro_name = p.get('name')
        is_repeat = p.get('repeat')

        if not macro_name:
            raise ValueError('Missing macro name')
        
        data = load_data()

        if kind == 'RUN_MACRO':
            macro = data["data"]["macros"][macro_name]

        elif kind == 'RUN_MULTI_MACRO':
            macro = data["data"]["multi_macros"][macro_name]

        if not macro:
            raise ValueError(f'Unknown macro: {macro_name}')
        
        rm.start_macro(
            post_command_result, 
            post_repeat_command, 
            command_id, 
            macro_name,
            macro, 
            kind, 
            is_repeat,
            data)
    else:
        raise ValueError(f'Unsupported command: {kind}')


def connect_server():
    global screen_stop

    last_beat = 0.
    screen_stop, screen_thread, screen_watching = start_screen_thread(shutdown)

    headers = {'Authorization': f'Bearer {env.DEVICE_TOKEN}', 'X-Device-ID': env.DEVICE}
    with httpx.Client(base_url=env.CLIENT_URL+'/api/agent', headers=headers, timeout=10) as client:
        while not shutdown.is_set():
            try:
                # 주기적인 연결
                if time.monotonic() - last_beat >= env.HEARTBEAT:
                    r = client.post('heartbeat', json={'status': rm.state, 'last_error': rm.last_error})
                    if r.status_code == 404:
                        continue

                    data = r.json()

                    # 웹페이지를 보고 있을 때만 화면 공유
                    if data.get("screen_watching"):
                        screen_watching.set()
                    else:
                        screen_watching.clear()

                    r.raise_for_status()
                    last_beat = time.monotonic()

                # 명령 받기
                r = client.get('commands/next')

                r.raise_for_status()

                # 명령 실행
                cmd = r.json().get('command')
                if cmd:
                    command_id = str(cmd['id'])
                    try:
                        execute(cmd, command_id)

                        # 명령 결과를 매크로 중지일 땐 done, 그 외엔 claimed로 처리; 매크로는 실행이 종료되면 done으로 처리됨
                        result = {'status': cmd["type"].upper() == "STOP" and 'done' or 'claimed', 'error': ''}
                    except Exception as e:
                        print(f'{datetime.datetime.now().strftime("%H:%M")} - Command {command_id} failed: {e}')
                        result = {'status': 'failed', 'error': str(e)[:500]}

                    # Backend must deduplicate commands and atomically claim them.
                    ack = client.post(f'commands/{command_id}/ack', json=result)
                    ack.raise_for_status()

            except httpx.HTTPStatusError as e:
                print(f'{datetime.datetime.now().strftime("%H:%M")} - {e.request.url}; Backend returned {e.response.text}')

            except (httpx.HTTPError, KeyError) as e:
                print(f'{datetime.datetime.now().strftime("%H:%M")} - Connection/protocol error: {e}')

            except ValueError as e:
                print(f'{datetime.datetime.now().strftime("%H:%M")} - ValueError: {e}')

            shutdown.wait(env.POLL)

    screen_stop.set()
    screen_thread.join(timeout=2)
    rm.stop_macro()


def select_menu(multi_macro_names: list[str], macro_names: list[str]):
    selected = ""

    while True:
        print(f'\n\r{datetime.datetime.now().strftime("%H:%M")} - 🔗 실행할 매크로를 선택해주세요: ', end="", flush=True)

        try:
            selected = input().strip()
        except EOFError as e:
            print("\n❌ 입력이 취소되었습니다. agent를 종료합니다.")
            sys.exit(0)

        if selected in multi_macro_names:
            return "multi_macros", selected
        elif selected in macro_names:
            return "macros", selected
        else:
            print(f'\n\r{datetime.datetime.now().strftime("%H:%M")} - ❌ 매크로를 찾을 수 없습니다: {selected}')
            print(f'🔗 사용 가능한 매크로 목록: {", ".join(multi_macro_names + macro_names)}')


def execute_on_local():
    while not shutdown.is_set():
        if rm.state == "idle":
            data = load_data()
            multi_macro_names = [name for name, _ in data["data"]['multi_macros'].items()]
            macro_names = [name for name, _ in data['data']['macros'].items()]
            
            kind, macro_name = select_menu(multi_macro_names, macro_names)
            macro = data["data"][kind][macro_name]

            print(f"{datetime.datetime.now().strftime("%H:%M")} - 🔁 반복 실행 여부 선택")
            is_repeat = select_yes_no()

            print(f'{datetime.datetime.now().strftime("%H:%M")} - ⚠️ 현재 매크로를 종료하려면 "q"를 누르세요.\n')

            rm.start_macro(
                post_command_result, 
                post_repeat_command, 
                shutdown,
                None,
                macro_name,
                macro, 
                kind, 
                is_repeat, 
                data)

        shutdown.wait(2)

        if msvcrt.kbhit():
            key = msvcrt.getwch()
            if key.lower() == 'q':
                print(f'\n\r{datetime.datetime.now().strftime("%H:%M")} - ⛔ 매크로 중지')
                rm.stop_macro()

    rm.stop_macro()


def main():
    if not env.CLIENT_URL.startswith('https://') and not env.CLIENT_URL.startswith('http://localhost'):
        raise SystemExit('API_BASE_URL must use HTTPS (except localhost)')

    print("\n🔗 서버와 연결하시겠습니까?")
    yes = select_yes_no()

    print(f'\n{datetime.datetime.now().strftime("%H:%M")} - ✅ 에이전트 정상 실행중 id: {env.DEVICE}')

    # 서버 연결해서 실행
    if yes:
        connect_server()
    # 로컬로 실행
    else:
        execute_on_local()


def apply_restart():
    print("\n바탕화면에 있는 바로가기 파일을 찾고 있습니다...\n")

    mc.window_width = [0.335, 0.658]  

    # 바탕화면 경로 가져오기; 윈도우 환경에 따라 절대적인 경로가 다르기 때문에 컴퓨터에 저장되어 있는 바탕화면 경로를 가져오는 방법을 사용
    buffer = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(
        None,
        0x0010,  # CSIDL_DESKTOPDIRECTORY
        None,
        0,
        buffer
    )

    desktop = Path(buffer.value)

    # 파일이름은 항상 동일(구글 플레이 for PC 기준)
    rm.target_path = desktop / "오늘도 환생 2  방치형 디펜스 RPG.lnk"
    if rm.target_path.exists():
        print(f"✅ 파일을 정상적으로 찾았습니다: {rm.target_path}")
    else:
        print(f"❌ 파일을 찾을 수 없습니다. 파일을 추가하고 다시 시도해주세요.")
        sys.exit(0)

    try:
        print("\n🔁 자동 재실행 기능을 사용하시겠습니까?")
        yes = select_yes_no()
        if not yes:
            return
        
        restart_time = input("⏱️ 자동 재실행 시간 설정(기본 3600초)(숫지만 입력): ")
        restart_time = int(restart_time)
    except EOFError as e:
        print("\n❌ 입력이 취소되었습니다. agent를 종료합니다.")
        sys.exit(0)
    except ValueError:
        restart_time = 3600

    rg.set_restart(shutdown, rm.target_path, restart_time)


def apply_update():
    update_info = cu.check_update()
    print(f"🚀 agent.exe v{cu.get_current_version()} 실행 중...")
    if not update_info[0]:
        return

    print(f"\n🎉 새로운 버전이 있습니다: v{update_info[1]['version']} 🎉\n")
    print(f"✅ 업데이트 하시겠습니까?")

    yes = select_yes_no()
    if not yes:
        return

    updater = os.path.join(BASE_DIR, "updater.exe")
    subprocess.Popen(
        [
            updater,
            str(os.getpid()),
            json.dumps(update_info[1]),
            sys.executable
        ], cwd=BASE_DIR, creationflags=subprocess.CREATE_NEW_CONSOLE)

    sys.exit(0)


if __name__ == '__main__':
    def handle_signal(_signum, _frame):
        shutdown.set()
        rm.stop_macro()
        rg.stop_restart()

    # 시그널 등록
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    # 업데이트 확인
    apply_update()
    # 재시작 설정
    apply_restart()
        
    main()
