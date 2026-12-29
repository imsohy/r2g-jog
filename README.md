<p align="center"><img src="docs/jog_gui_v2.png" alt="R2G Jog 창" width="843"></p>

# R2G Jog — 두산 M0609 + OnRobot RG2 조그·교시 창

- 9기 ready2go 팀(@9기_SDG)이 실물 로봇 교시·측정용으로 쓰는 Tkinter 조그 창입니다.
- 교시 도구일 뿐 작업 실행 코드가 아닙니다.<br>
- **처음에는 로봇 주변을 비우고 느린 속도로 써 보세요.**

## 먼저 확인할 항목(아래는 해당 팀의 설정값 예시)
| 무엇 | 어디 | 우리 값 |
| :--- | :--- | :--- |
| 펜던트 TCP 이름·툴(무게) 이름 | `config/calibration/calibration_meta.yaml` | `GrippedToolShort` / `ToolWeightShort` |
| gohome 관절각 | `config/poses.yaml` | `[0, 0, 90, 0, 90, 0]` |
| RG2 IP | 실행 인자 `--rg2-ip` 또는 환경변수 `RG2_HOST` | `192.168.1.1` |
| 드라이버 서비스 접두어 | 실행 인자 `--srv` | `/dsr01/dsr_controller2` |
| 좌표로 이동(posj) 관절 제한 | `ready2go_skills/nodes/jog_gui.py` 의 `J5_MAX, J3_MIN` | J5 ≤ 133°, J3 ≥ 10° (우리 셀 기준) |
| ROS 도메인·DDS | 각자 터미널 환경 (`ROS_DOMAIN_ID`, `CYCLONEDDS_URI`) | 70, lo 전용 설정 |

- 펜던트의 TCP·툴 이름이 yaml과 다르면 창 위에 빨간색이 표시되고 이동 버튼이 Dimmed됩니다. 펜던트 또는 yaml을 수정하세요. (창의 `TCP 관리 → 현재값을 조그에 저장` 버튼 = 확인창 뒤 yaml 을 펜던트 값으로 저장)
- RG2 IP가 없으면 그리퍼 칸만 "RG2 IP 없음"으로 표시되고 나머지는 동작합니다.

## 필요한 항목
- ROS 2 Jazzy, 두산 ROS 2 드라이버(`dsr_msgs2`)가 실행 중이고 그 워크스페이스를 source 한 터미널
- `sudo apt install python3-tk python3-yaml` / `pip install pymodbus`
- 그리퍼: OnRobot Compute Box 에 Modbus TCP(포트 502, unit 65)로 직접 붙음 (로봇 컨트롤러 거치지 않음)

## 실행
```bash
source /opt/ros/jazzy/setup.bash
source <두산 드라이버 워크스페이스>/install/setup.bash
git clone https://github.com/AI-ROBOT-VICTOR/r2g-jog.git && cd r2g-jog
./run.sh --rg2-ip 192.168.1.1          # 또는 python3 -m ready2go_skills.nodes.jog_gui --rg2-ip ...
```
`config/` 는 이 폴더 안 것을 자동으로 찾습니다.<br>
다른 곳이면 `--config-dir <경로>` 또는 환경변수 `READY2GO_CONFIG_DIR`.  
매번 입력하기 귀찮으면 `~/.bashrc` 에 alias 한 줄 (clone 위치·IP·source 경로는 자기 것으로):
```bash
alias r2gjog='source /opt/ros/jazzy/setup.bash && source <두산 드라이버 워크스페이스>/install/setup.bash && ~/r2g-jog/run.sh --rg2-ip 192.168.1.1'
```

## 화면
- **위**: 툴 상태 띠 · 툴 힘(reset 시점 대비 변화, 화면 표시만) · 꾹 누르기 속도(2–20 %) · posx/posj 지금 값(copy = 그 줄 복사, 둘 다 copy = posx·posj 두 줄 한 번에)
- **관절 이동 / 직선 이동(base_link 기준)**: −/+ 는 로봇의 *지금* 위치에서 증분만큼. 꾹 누르면 연속 조그(손 떼면 정지, 최대 5초)
  입력칸을 수정하면 노란색 → "입력값으로 movej/movel" 목표. "지금 값" = 고친 칸 취소
- **speedl teleop**: 체크박스 활성화된 경우만 동작. 누르는 동안 움직이고 떼면 정지(최대 5초), 여러 키 동시 입력 가능. 입력칸에 커서가 있으면 무시
  W/S Y+/− · D/A X+/− · Z/C Z+/− · I/K Rx+/− · L/J Ry+/− · U/O Rz+/− (base 기준, 시작할 때 기준 좌표계를 base로 맞춤)
  H = gohome (확인창 뒤, 진행 중인 teleop 은 먼저 멈춤).
  속도 = 꾹 누르기 속도 % × 250 mm/s (회전 60 °/s). 멈춘 뒤에는 키를 뗐다가 다시 눌러야 움직임
- **servol 모드**: 켜면 직선 이동 −/+ 클릭이 목표에 누적되어 로봇이 멈추지 않고 이어서 따라감 (관절 이동은 그대로)
  목표가 로봇보다 50 mm·15° 넘게 앞서면 클릭 거부. 멈춰 있을 때 다시 누르면 목표를 지금 위치로 다시 잡음
  정지는 빠른 정지(quick stop)로 두 번 보냄. speedl teleop 과 동시에 켤 수 없음
- **좌표로 이동**: `posx([...])` → movel, `posj([...])` → movej, 숫자만이면 물어봄. 이동 전 확인창. Ctrl+A 전체 선택
- **그리퍼 기울이기 / 정렬·회전**: TCP 위치 고정, 돌기 전 확인창. 정렬이 끝나면 직접교시가 켜짐
- **그리퍼**: 닫기(힘) · 최대 열기 · 폭만큼 열기 · 직접교시 ON/OFF · gohome(확인창)
- **정지**: 빨간 버튼 · Esc · Space(입력칸에 커서가 없을 때). 결과(제어기 수락/거부/응답 없음)가 아래 상태줄과 터미널에 뜸.
- **비상정지 해제**: 소프트웨어 안전정지(충돌·한계)만, 확인창 뒤. 물리 비상정지 버튼은 직접 풀어야 하고, 안전정지2·서보 꺼짐2는 펜던트에서 복구

## 주의
- 실물 로봇에서 쓰는 도구입니다. 기능 사용하기 전 주변에 충돌 요인이 없는지 먼저 확인하세요.
- 같은 로봇에 다른 프로그램이 동시에 명령을 보내지 않게 하세요.
## 라이선스
- ROKEY 협동로봇2 Jog 원저작자 : 두산로보틱스 ROKEY 부트 캠프 Tutor 이충현<br>
- Rx/Ry/Rz제어, 정렬, 비상정지, 직간접교시 등 추가 기능 개발 : 두산로보틱스 ROKEY 부트캠프 9기 서동권 
- Teleoperation(SpeedL), ServoL, TCP, Toolweight 추가 기능 개발 : 두산두보틱스 ROKEY 부트캠프 9기 백승민 
- 출처: 저장소 `Jik-Kim/ready2go` (2026.10.09 기준, ecba10e), 강의 rokey_cobot2 jog 화면을 바탕으로 수정
- 팀 프로젝트 [Jik-Kim/ready2go](https://github.com/Jik-Kim/ready2go)의 `ready2go_skills` 를 바탕으로 조그 창만 분리한 Repository<br>

## ArmToEyes 포크 · TCP 관리

기존 조그 창에서 **TCP 관리**를 연다. 시작과 창 열기 시 제어기의 활성 TCP와 툴 이름을 조회한다. 빈 이름과 조회 실패(?)는 구분한다. 창을 열거나 프로필을 선택하는 것만으로 제어기에 설정을 쓰지 않는다.

**DART에서 불러오기**를 누르면 같은 작업공간의 `branches/system-interfaces` 조회 도구로 TCP와 Tool Weight 목록을 PC에 저장한다. 같은 이름으로 다른 값이 있으면 덮어쓸지 묻는다. 등록 목록을 읽을 수 없는 경우 기존 PC 목록은 유지한다. **다시 조회**는 현재 제어기 이름과 PC 목록을 갱신한다.

TCP와 Tool Weight를 각각 고른 뒤 **조합 저장**으로 이름을 붙인다. **그리퍼 조합**에서 저장한 이름을 고르면 두 항목과 **툴도 변경**이 선택된다. **조합 삭제**는 이 PC의 조합만 지운다. 실제 장착과 두 이름을 확인한 뒤 적용한다.

1. **다시 조회**로 제어기 이름과 조그가 기대하는 이름을 비교한다. **TCP 선택**에서 펜던트에 등록된 이름을 고르거나 직접 입력한다. 목록에는 `GripperDA_v1`, `GrippedToolShort`처럼 TCP 이름만 표시한다. XYZABC는 로컬 프로필에 기록한 플랜지 기준 mm, ZYZ 도 단위다. 펜던트에 등록된 실제 수치와 대조한다.
2. 실제 장착에 맞는 툴로 바꿔야 하는 경우만 **툴도 변경**을 선택하고 등록 이름을 확인한다. 목록은 로컬 후보이며 장착을 자동 판별하지 않는다.
3. 로봇 대기 상태에서 **제어기에 적용**을 확인한다. 변경이 없으면 모드를 바꾸지 않는다. 자동 모드였다면 수동으로 전환하고, 실제 수동 모드와 대기 상태를 확인한 뒤 변경할 이름만 TCP, 툴 순으로 적용한다. 각 요청 직후 제어기에서 두 이름을 다시 읽는다. 기본은 수동 유지다. **자동 모드로 복귀**를 선택한 경우에만 원래 자동 모드였고 두 이름 모두 조그 설정과 일치할 때 자동 복귀를 요청하고 재확인한다. 거부·시간 초과·불일치 시 다음 설정 요청과 자동 복귀를 시도하지 않는다. 일부만 적용될 수 있으므로 표시된 실제 모드와 이름을 확인한다.
4. 제어기 설정이 실제 장착과 일치할 때만 **현재값을 조그에 저장**으로 로컬 YAML의 기대 이름을 갱신한다. 기존 이동 전 일치 검사와 정지 기능을 유지한다. 변경 전 입력한 동작 좌표는 새 TCP 기준으로 다시 확인한다.

기본 파일은 `~/ArmToEyes/data/system-interfaces/calibration/camera_profiles.json`이다. 다른 위치는 `R2G_CAMERA_PROFILES`로 지정한다. 조그에서 카메라 보정 파일이나 그 활성 선택을 변경하지 않는다. 카메라 프로그램에서도 동일한 TCP 기준을 선택한다.

ROS 서비스는 기존 제어기 접두어 아래의 `tcp/get_current_tcp`, `tcp/set_current_tcp`, `tool/get_current_tool`, `tool/set_current_tool`이다. 새 TCP 정의 생성과 툴 무게 수치 변경은 지원하지 않는다. 오프라인 검사는 `python3 -m pytest tests/test_tcp_profiles.py`로 실행한다.

### TCP 거부 진단

두산의 [TCP 선택](https://doosanrobotics.github.io/doosan-robotics-api-manual/GL013305/mode/common/tcp/set_tcp.html)과 [툴 선택](https://doosanrobotics.github.io/doosan-robotics-api-manual/GL013306/mode/common/tool/set_tool.html)은 수동 모드에서 등록된 이름을 사용한다. 대기 상태만으로는 수동 모드인지 알 수 없다. 12월 29일의 기존 조그 오류 기록에는 적용 시점의 모드가 빠져 있었다.

- 두 이름이 비어 있으면 실제 장착과 일치하는 펜던트 등록값을 먼저 확인한다. TCP만 설정하면 툴은 빈 상태로 남는다.
- 수동 모드에서도 거부되면 작업을 중단하고 펜던트의 등록 이름·알람과 조그 터미널의 요청 및 재조회 로그를 대조한다. 카메라 파일에 저장된 이름은 제어기 등록을 보장하지 않는다.
- 조그에서 모드 및 이름 변경만 수행한다. 이 절차는 이동, 서보 켜기, 보호정지 해제 명령을 보내지 않는다.
