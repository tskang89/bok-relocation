# 한국은행 지방이전 관련 각계 의견

한국은행 본점의 지방 이전에 대한 국내외 인사와 언론의 의견을 반대, 중립 및 신중, 찬성으로 나누고 정치인, 관료, 학계, 언론, 해외, 한국은행, 세종시별로 정리한 홈페이지.

- 홈페이지: https://tskang89.github.io/bok-relocation/
- `opinions.json`: 실린 의견. 내용은 여기서만 고친다.
- `build.py`: 새 항목을 검사해 넣고(`--add new.json`) `_site/index.html` 을 만든다. 항목 꼴은 파일 머리말 참조.
- `template.html`: 화면 틀과 서식.

`main` 에 푸시하면 GitHub Actions 가 페이지를 만들어 배포한다. 하루 두 번(운영 PC 시각 오전 6시와 오후 6시) 새 의견을 찾아 추가한다.
