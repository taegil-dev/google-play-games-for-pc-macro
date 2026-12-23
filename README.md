<div align=center>

# Google Play Games for PC Macro

[![python](https://img.shields.io/badge/Python->=v3.6-green?logo=python)](https://www.python.org/)
[![venv](https://img.shields.io/badge/venv-env-green)](https://google.play/games/ko-kr/)
[![google play](https://img.shields.io/badge/google_play-emulator-green?logo=googleplay)](https://google.play/games/ko-kr/)

</div>

- [Google Play Games for PC Macro](#google-play-games-for-pc-macro)
  - [지원하는 게임](#지원하는-게임)
  - [실행 방법](#실행-방법)
    - [요구사항](#요구사항)
    - [편집기에서 실행](#편집기에서-실행)
    - [에이전트 빌드](#에이전트-빌드)
  - [매크로 에디터](#매크로-에디터)
    - [에디터 빌드](#에디터-빌드)

## 지원하는 게임

- Endless Frontier 2

## 실행 방법

### 요구사항

- above Python 3.6
- F11 maximizing on Google Play Games for PC

### 편집기에서 실행

``` bat
cd agent
python -m venv .venv
.\.venv\Scripts\activate.bat
.\.venv\Scripts\Python.exe -m pip install -r requirements.txt
.\.venv\Scripts\Python.exe agent.py
```

(작업 디렉토리가 이미 agent라면 cd agent는 무시)

### 에이전트 빌드

``` bat
cd agent
.\.venv\Scripts\python.exe -m PyInstaller --clean --onefile --console --name agent --icon "favicon.ico" --collect-all rapidocr --add-data "templates;templates" --distpath "." agent.py
.\.venv\Scripts\python.exe -m PyInstaller --clean --onefile --console --name updater --distpath "." ./updater/updater.py

```

(작업 디렉토리가 이미 agent라면 cd agent는 무시)

## 매크로 에디터

미리 정의된 게임의 UI `pos`, `swipe`, 조건 체크를 조합하여 매크로로 사용할 수 있는 `multi_macro`, `macro`, `sequence`를 만들 수 있는 `tool`입니다.

### 에디터 빌드

```bat
cd ./agent/macro_editor
..\.venv\Scripts\python.exe -m PyInstaller --clean --onefile --noconsole --name editor --icon "favicon.ico" --add-data "assets;assets" --distpath "." macro_editor.py
```

(작업 디렉토리가 이미 macro_editor라면 cd ./agent/macro_editor는 무시)
