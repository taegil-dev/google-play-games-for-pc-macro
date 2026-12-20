import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

import httpx # type: ignore
import psutil # type: ignore

import check_update as check_update

BASE_DIR = getattr(sys, "frozen", False) and Path(sys.executable).resolve().parent or Path(__file__).resolve().parent.parent

exclude_files = ["updater.exe", "release.zip", ".env.example"]


def update_version(new_version: str):
    path = BASE_DIR / "version.json"
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    data["version"] = new_version

    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


def get_current_version():
    path = os.path.join(BASE_DIR, "version.json")

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)["version"]


def move_folder_files(src_folder: Path, dest_folder: Path):
    dest_folder.mkdir(parents=True, exist_ok=True)

    for file in src_folder.iterdir():
        if file.name in exclude_files:
            continue

        dest = dest_folder / file.name

        if file.is_dir():
            move_folder_files(file, dest)
        else:
            os.replace(file, dest)


def main():
    pid = int(sys.argv[1])

    update_info = check_update.check_update()
    if not update_info[0]:
        print("업데이트 필요 없음")
        return
    
    assets = update_info[1]

    # 기존 Agent 종료 대기
    proc = None
    try:
        proc = psutil.Process(pid)
        proc.wait(timeout=30)
    except psutil.NoSuchProcess:
        pass
    except psutil.TimeoutExpired:
        print("대기 시간 초과")
        return
    
    if proc and proc.is_running():
        print("agent.exe 종료 실패; 업데이트 실패")
        return

    temp_folder = BASE_DIR / "temp"
    temp_folder.mkdir(exist_ok=True)

    current_version = get_current_version()

    banner = r"""
    _   _ ____  ____    _  _____ _____
    | | | |  _ \|  _ \  / \|_   _| ____|
    | | | | |_) | | | |/ _ \ | | |  _|
    | |_| |  __/| |_| / ___ \| | | |___
    \___/|_|   |____/_/   \_\_| |_____|
    """

    print(banner)
    print(f"\n버전 {current_version} -> {assets['version']} 업데이트 중...\n")
    print(f"잠시만 기다리세요...\n")
    for asset in assets["assets"]:
        with httpx.stream(
            "GET", 
            asset["url"], 
            follow_redirects=True, 
            timeout=30) as response:

            response.raise_for_status()

            total_size = int(asset["size"] or 0)
            downloaded = 0
            with open(temp_folder / asset["filename"], "wb") as f:
                for chunk in response.iter_bytes():
                    f.write(chunk)
                    downloaded += len(chunk)

                    if total_size > 0:
                        progress = min(downloaded / total_size, 1.0)
                        bar_length = 30
                        filled = int(bar_length * progress)

                        bar = "█" * filled + "░" * (bar_length - filled)

                        print(
                            f"\r[{bar}] {progress * 100:5.1f}% "
                            f"({downloaded / 1024 / 1024:.1f} / "
                            f"{total_size / 1024 / 1024:.1f} MB)",
                            end="",
                            flush=True
                        )
            print()

    with zipfile.ZipFile(temp_folder / "release.zip", "r") as zip_ref:
        zip_ref.extractall(temp_folder)


    # 가져온 파일 덮어쓰기; 단, updater.exe와 release.zip은 제외; updater.exe는 현재 실행 중, 그래서 updater.exe는 수정하면 다시 설치
    for file in temp_folder.iterdir():
        print(f"Moving {file.name} to {BASE_DIR}")
        if file.name in exclude_files:
            continue

        if file.is_dir():
            move_folder_files(file, BASE_DIR / file.name)
            continue

        if file.name == "updater.exe":
            os.replace(
                temp_folder / file.name, 
                BASE_DIR / "updater" / file.name)
        else:
            os.replace(
                temp_folder / file.name, 
                BASE_DIR / file.name)

    # version.json의 버전 업데이트; 그냥 json 수정해서 업로드 하면 되지만 개발 중에 귀찮아서 깃헙 릴리즈 태그로 업데이트
    update_version(assets["version"])

    # 폴더 삭제; 내부 파일 포함
    shutil.rmtree(temp_folder)

    agent = os.path.join(BASE_DIR, "agent.exe")
    subprocess.Popen([agent], cwd=BASE_DIR, creationflags=subprocess.CREATE_NEW_CONSOLE)

    sys.exit(0)


if __name__ == "__main__":
    main()