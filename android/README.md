# 사진 정리 (안드로이드) 개발 메모

- 구조: `src/.../Main.java`(갤러리 읽기·휴지통·이동, 화면과 잇는 `A` 함수) + `assets/index.html`(화면) + `assets/group.js`(중복 판정 규칙). 외부 라이브러리와 인터넷 권한 없음.
- 빌드: SDK build-tools 35.0.0, platforms;android-35, JDK 21. `VC=버전번호 VN=1.x KEYSTORE=... KEYPASS=... SDK=... ./build.sh` → `out/photo-manager.apk`. 덮어 설치하려면 **같은 서명 키**가 필요하다(키는 저장소에 올리지 않는다).
- 자동 시험: main에 `android/**`를 올리면 Actions가 안드로이드 31·34·36에서 `ci/test.py`를 돌리고 결과를 `ci-results` 가지(`<버전>/report.txt`, 화면 캡처)에 남긴다. 부팅 직후 저장소가 준비되기 전에 사진을 넣으면 `시험 파일` 수가 14보다 적게 나와 헛실패한다 → 넣기 전에 준비를 기다리고 개수를 확인하도록 고칠 것.
- 화면만 빠르게 볼 때: `ci/screen_mock.py`(경로는 자기 환경에 맞게 수정).
- 배포: `app/photo-manager-<버전>.apk`와 `app/index.html`을 고친 뒤 `git push origin main main:gh-pages`.
- 이미 구현됐지만 화면에 없는 것: `A.move`(폴더 이동, 결과 확인 포함).
- 실기기 규모: 약 2만 8천 개. 1.0에서 연사 묶음이 1,600개 넘게 나왔다.
- 1.1: 구도가 같은 묶음은 `pick`(AI가 1장 선택, 월별 훑어보기), 영상·캡처·비율 다름·장면 차이는 `ask`. 기준은 `group.js`의 `classify`(연사 평균 차이 16 이하, 그 밖 9 이하). 진단 내용의 「확인 필요 이유·장면 차이값」으로 기준을 다듬는다.
