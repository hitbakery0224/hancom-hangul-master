# 한컴 한글 마스터

> Claude 스킬 이름: `hwpx-academic`

학술용 한글(.hwpx) 문서를 만드는 Claude 스킬입니다. Markdown + LaTeX 수식으로 원고를 쓰면 한컴오피스 한글 문서로 빌드하고, **실제 한컴으로 열어 수식을 다시 계산·렌더한 뒤 자동 검사**까지 합니다.

논문, 교재의 한 장, 강의 노트, 과제·실험 보고서, 학위논문처럼 수식·각주·캡션·상호 참조가 많은 문서를 위한 스킬입니다.

![종합 시연 문서의 세 쪽: 화학 반응식과 번호 붙은 수식, 글 옆 그림, 행렬·cases 수식과 기호 표, 예제 상자, 하위 그림 (a)(b)와 측정값 표](docs/showcase.png)

<sub>위 그림은 [`examples-showcase/showcase.md`](examples-showcase/showcase.md) 원고 하나로 만든 8쪽짜리 결과 보고서의 일부입니다. 전체는 [`showcase.pdf`](examples-showcase/showcase.pdf)에서 볼 수 있습니다.</sub>

## 원고는 이렇게 씁니다

```markdown
---
preset: report
title: 단진자의 주기 측정
cover: {과목: 일반물리학실험, 이름: 홍길동}
---

# 이론

작은 진폭에서 주기는 다음과 같다.[^1]

$$ T = 2\pi \sqrt{\frac{L}{g}} $$ {#eq:period}

식 @eq:period로 구한 값을 @tbl:data에 정리하였다[@taylor].

Table: 측정 결과 {#tbl:data}

| 길이 (m) | 주기 (s) |
|---|---|
| 0.50 | 1.42 |

[^1]: 진폭이 10° 이하일 때.

::: references
[@taylor] J. R. Taylor, *An Introduction to Error Analysis*, 1997.
:::
```

→ 표지, 번호 붙은 수식 (1), "표 1", 각주, 참고문헌 [1]이 들어간 한글 파일이 나옵니다.

## 기능

- **수식**: LaTeX → 한컴 수식 스크립트 자동 변환 (분수, 근호, 첨자, 적분·합, 행렬, cases, aligned 정렬, 그리스 문자, 화살표 등). 한컴에서 렌더해 확인한 규칙으로 변환합니다 — 함수 이름 기울어짐, 첨자 뒤 글자 겹침 같은 한컴 특유의 문제를 피합니다.
- **번호와 참조**: 수식 번호 (1) / (4.1), 그림·표 캡션 번호, `@eq:x` `@fig:x` `@tbl:x` `@sec:x` 상호 참조 — 뒤에 붙는 조사(은/는, 이/가, (으)로 …)도 번호 읽는 소리에 맞게 고쳐 줍니다.
- **학술 구성 요소**: 표지, 각주, 미주, 참고문헌([@key] 인용 → [1]), 차례·그림 차례·표 차례(쪽 번호는 실제 렌더에서 읽어 채움), 부록 번호(A.1), 예제 상자, 삼선표, 셀 병합 표, CSV 표.
- **그림**: PNG·JPG·SVG·PDF, 하위 그림 (a)(b), 글 옆 배치, 테두리·회전·자르기, matplotlib 그래프 도우미(한글 글꼴, 인쇄 크기에 맞춘 글자).
- **실험 보고서**: siunitx 단위(`\SI{9.81 \pm 0.05}{m/s^2}`), 측정 데이터 CSV → 표, 표지 항목, 예제 틀(`examples/lab/`). `.hwp` 제출용 저장도 지원.
- **양식 프리셋**: paper / thesis / textbook / report, 한국식 제목 번호(Ⅰ. 1. 1) (1)), 장 번호, 2단, 용지(A4·B5·신국판 등).
- **검증**: 숨김 한컴 인스턴스로 열어 저장 → PDF·PNG 렌더 → LaTeX 잔여물, 미해결 참조, 빈 쪽, 쪽 밖 글자, 본문보다 넓은 수식을 자동 검사.
- **기존 문서**: `.hwp` → `.hwpx` 변환, 문단·수식·표 구조 보기(`inspect_hwpx.py`).
- **너그러운 원고 처리**: LLM이나 사람이 흔히 내는 원고 실수(`\( \)` 구분자, 콜론 빠진 각주 정의, 따옴표 없는 머리글 값, HTML 태그 등)는 고쳐서 받아 주고 경고만 남깁니다. 자동 생성 원고 400여 개로 시험했습니다.
- **긴 수식**: 본문 폭을 넘는 수식은 렌더 단계에서 자동으로 줄여 한 줄에 맞춥니다(수식 번호 자리 확보).

## 요구 사항

- Windows + 한컴오피스 한글 2024 (렌더·검증 단계에 필요. 빌드만은 한컴 없이도 됩니다)
- Python 3.10+, `pywin32`, `PyMuPDF`, `PyYAML`, `Pillow`

```
pip install pywin32 pymupdf pyyaml pillow matplotlib numpy
```

## 설치

**Claude Code**: `hwpx-academic` 폴더를 `~/.claude/skills/` 아래에 복사합니다.

```
git clone https://github.com/hitbakery0224/hancom-hangul-master.git
cp -r hancom-hangul-master/hwpx-academic ~/.claude/skills/
```

**Claude 앱(claude.ai)**: [Releases](https://github.com/hitbakery0224/hancom-hangul-master/releases/latest)의 `hwpx-academic.skill` 파일을 스킬 관리 화면에서 업로드합니다. (렌더 검증은 한컴이 설치된 Windows에서만 동작합니다.)

## 사용 예

Claude에게 이렇게 말하면 됩니다.

> 이 마크다운 강의 노트(수식 있음)를 한글 파일로 만들어줘. 수식 번호는 (3.1)식으로, 목차도 넣어줘.

직접 실행할 때:

```
python hwpx-academic/scripts/build.py doc.md -o doc.hwpx
python hwpx-academic/scripts/finalize.py doc.hwpx -o doc_final.hwpx --pdf doc.pdf --png-dir png
```

원고 형식은 [`hwpx-academic/SKILL.md`](hwpx-academic/SKILL.md), 예제는 [`hwpx-academic/examples/doc.md`](hwpx-academic/examples/doc.md)를 보세요.

## 참고

`references/`의 한컴 기능 참고서는 한컴오피스 2024 도움말을 요약·정리한 것입니다. 한컴오피스와 한글은 한글과컴퓨터의 상표이며, 이 프로젝트는 한글과컴퓨터와 관련이 없습니다.

## 라이선스

MIT
