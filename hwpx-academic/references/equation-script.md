# 한컴 수식 스크립트 참고서

Sources: the Hancom 2024 help (summarized by a local LLM, then checked) and two community syntax sheets. Every item marked ✔ was rendered in Hancom 2024 (13.0) on 2026-12-16 and checked by eye. Write the script inside `<hp:script>`. After you change it, `finalize.py` must recompute the size.

## 1. 기본 문법

| 목적 | 스크립트 | 비고 |
|---|---|---|
| 묶기 | `{ … }` | 묶음은 항상 중괄호. 긴 덩어리도 `{}`로 감싼다 |
| 분수 | `{a} over {b}` ✔ | 가로선 없는 위아래: `{a} atop {b}` |
| 근호 | `sqrt {x}` ✔, `root {3} of {x}` ✔ | |
| 위/아래 첨자 | `x ^{2}`, `x _{i}` ✔ | `SUP`/`SUB`도 같음 |
| 줄 바꿈 | `#` | cases, pile, matrix, eqalign 행 구분 |
| 칸 맞춤 | `&` | 행렬 열 구분, eqalign 정렬 기준 ✔. cases 안에서는 어긋남 (아래 §4) |
| 공백 | `~` 보통, `` ` `` 얇은 공백 ✔ | 스크립트 안의 일반 공백은 구분자일 뿐 간격이 되지 않음 |
| 글꼴 | `rm` 로만, `it` 기울임, `bold`, `rmbold` | `rm … it`로 범위를 닫는다 ✔ |
| 따옴표 | `"text"` | 키워드 해석을 막는 글자 그대로. 단, 기울임체이고 안의 공백은 사라짐 ✔ |
| 색 | `COLOR {255,0,0} {x}` | |
| 큰 기호 | `bigg /` 등 | 뒤 기호를 키움 |
| 괄호 늘이기 | `left ( … right )` ✔ | `left [`, `left lbrace`, `left |`, `left langle … right rangle` ✔ |

## 2. 구조 명령

| LaTeX | 한컴 | 검증 |
|---|---|---|
| `\sum_{n=1}^{\infty}` | `sum _{n = 1} ^{inf}` | ✔ |
| `\prod`, `\coprod` | `prod`, `coprod` | ✔ (prod) |
| `\int`, `\iint`, `\iiint`, `\oint` | `int`, `dint`, `tint`, `oint` | ✔ |
| `\bigcup`, `\bigcap` | `union`, `inter` (첨자 없는 작은 것: `SMALLUNION`, `SMALLINTER`) | |
| `\lim_{x\to0}` | `lim _{x -> 0}` (`Lim`은 대문자형) | ✔ |
| 행렬 | `matrix{a & b # c & d}`, `pmatrix`, `bmatrix`, `dmatrix`(세로줄) | ✔ |
| 열 단위 행렬 | `matrix col`, `lcol`, `rcol` | |
| 경우 | `cases{… # …}` | ✔ (§4 참고) |
| 세로 쌓기 | `pile{a # b}`, `lpile`, `rpile` | |
| 여러 줄 정렬 | `eqalign{a & = b # e f g & = h}` | ✔ `&` 위치(=)가 줄마다 맞춰짐. `rpile`+`lpile` 조합은 분수가 있으면 기준선이 어긋나므로 쓰지 말 것 |
| 이항계수 | `{n} choose {k}` 또는 `binom {n} {k}` | ✔ (binom) |
| 화살표 위 글 | `A REL <-> {위} {아래} B`, `A BUILDREL <-> {위} B` | |
| 사선(부정) | `not =` | |
| 장식 | `hat`, `check`, `tilde`, `acute`, `grave`, `dot`, `ddot`, `bar`, `vec`, `dyad`(양쪽 화살표), `under`(밑줄), `arch` | ✔ (hat, bar, vec, dot, ddot, tilde, under) |

## 3. 기호 키워드

대소문자가 다르면 다른 기호다(소문자 = 작은/홑, 대문자 = 이중/큰).

- 그리스 소문자: `alpha … omega` ✔. 변형 `vartheta varpi varsigma varupsilon varphi varepsilon` ✔
- 그리스 대문자: `GAMMA DELTA THETA LAMBDA XI PI SIGMA UPSILON PHI PSI OMEGA` ✔ (기울임으로 나옴)
- 특수: `ALEPH hbar imath jmath LITER(ℓ) WP(℘) IMAG(ℑ) ANGSTROM OHM MHO`
- 관계: `<= >= != == approx sim simeq cong equiv propto ASYMP DOTEQ << >> PREC SUCC`
- 집합: `in`(∈) ✔, `notin`, `owns`(∋), `subset supset subseteq supseteq`, `cup cap`, `EMPTYSET`(`emptyset` ✔)
- 연산: `+-` `-+` ✔, `times` `DIVIDE`(`div` ✔) `cdot` `CIRC` `BULLET` `OPLUS OMINUS OTIMES ODOT` `DAGGER DDAGGER`
- 논리: `FORALL` ✔ (소문자 `forall`은 글자로 나옴 ✗), `EXIST` ✔ (소문자도 됨), `LNOT`, `THEREFORE`, `BECAUSE`
- 화살표: `->`/`rarrow`(→) ✔, `<-`/`larrow`, `<->`/`lrarrow`, `RARROW`(⇒) ✔, `LARROW`(⇐) ✔, `LRARROW`(⇔) ✔, `MAPSTO`(↦) ✔, `uparrow downarrow UPARROW DOWNARROW NEARROW SEARROW NWARROW SWARROW HOOKLEFT HOOKRIGHT`
  - ✗ `=>`는 ⇒가 아니라 `=` `>`로, `<=`는 ≤로 나온다. 이중 화살표는 반드시 대문자 키워드를 쓴다.
- 기타: `inf`(∞) ✔, `partial` ✔, `nabla` ✔, `prime`, `DEG`, `cdots`/`LDOTS`/`VDOTS`/`DDOTS` ✔, `ANGLE`, `TRIANGLE`, `BOT`, `TOP`, `VDASH`, `CENTIGRADE`
- 꺾쇠: 낱개 `langle`/`LANGLE`은 `<`로 나온다 ✗. 쌍이면 `left langle … right rangle` ✔, 낱개면 유니코드 `⟨` `⟩` ✔.

## 4. 렌더로 확인한 함정과 우회법

| 증상 | 원인 | 우회 (✔ 검증) |
|---|---|---|
| `sin x`가 "sinx"로 붙음 | 스크립트의 공백은 간격이 아님 | `rm sin it` + `` ` `` → "sin x" |
| `sin theta cos phi`에서 cos가 기울어짐 | 그리스 문자 뒤 함수 인식 실패 | 함수는 항상 `rm cos it` |
| `{rm e it} ^{-x}`에서 위첨자가 붕 뜸 | 묶음 높이 계산 | 중괄호 없이 `rm e it ^{-x}` |
| `{rm sin} x`에서 x까지 직립 | `rm` 범위가 안 닫힘 | 항상 `it`로 닫기 |
| `"if " x`가 기울고 공백 사라짐 | 따옴표 글자는 기울임, 공백 무시 | `rm "if" ~ it x` |
| `k _{B} rm ln it`에서 ln이 아래첨자에 붙음 | 첨자 뒤 여백 없음 | 첨자 뒤 함수 앞·`max _{i}` 뒤·첨자 다음 글자 앞에 `` ` `` 하나 (`~`는 너무 멀다 — 사용자 비교로 결정) |
| `x in A`, `a -> b`, `g propto h`가 붙어 보임 | 해당 기호에 좌우 여백 없음 | 양옆에 `` ` `` |
| cases 두 번째 열 어긋남 | `&` 정렬 오동작 | `&` 대신 `~~~` |
| `=`, `<=`, `!=`, `approx`, `equiv` | 한컴이 자체 간격을 줌 | 추가 간격 불필요 |
| 한글 | `rm "한글" it` 또는 따옴표 없이 그대로 | 렌더 정상 ✔ |
| `E = E`, `T = 2 pi`, `Delta G = ...`이 "E= E"처럼 왼쪽만 붙음 | 기울인 대문자(E, F, P, T, H, S…)가 오른쪽으로 넘쳐 연산자 왼쪽 여백을 먹음. 소문자 x, A, 첨자 뒤, `)` 뒤는 괜찮음 | 대문자 홀로 뒤, 그리고 강세(`bar`, `vec`, `dot`, `hat`, `bold`)·분수·`choose`·행렬 묶음 뒤의 `= + - times` 앞에 `` ` `` 하나. 이미 `` ` ``가 붙는 `propto` 등은 `` `` `` 두 개 (`italic_gaps`) |
| `P(B\|A)`, `E[X]`, `P(B)`가 대문자와 괄호·세로선이 겹쳐 보임 | 기울인 대문자(B–Z)의 윗부분이 오른쪽으로 튀어나옴 (렌더 확인, t16) | 대문자와 `( ) [ ] \|` 사이에 `` ` `` 하나: `P ` ( B ` \| A )`. 변환기가 자동으로 넣음 |
| `rm M it times 20`이 "M× 20" | 글꼴을 `it`로 되돌린 바로 뒤의 연산자는 왼쪽 여백이 사라짐 | `it`를 연산자 뒤로: `rm M times it 20` |
| 행렬 칸이 거의 붙음 "a11 a12" | 한컴 행렬 열 간격이 좁음 | `&` 양옆에 `` ` `` (`~`는 너무 넓다) |
| 화학식 `rm {C H _{3} C O O H}` 글자 사이가 벌어짐, H₂ O 틈 | 낱글자 토큰 + 첨자 뒤 간격 규칙 | 따옴표 단어로: `rm {"CH" _{3} "COOH"} it`. 화살표는 `~->~`, ⇌도 그대로 됨, 화학종 사이 `+`는 `` ` + ` `` (`\ce{}`가 자동 처리) |
| 지수 속 음수 `e ^{-a x}`의 − 뒤 틈 | 글꼴 모양 — 어떤 우회도 효과 없음 | 그대로 둔다 |
| `n - 1`이 "n−1"로 붙음 | 한컴이 숫자 앞 빼기에 간격을 덜 줌 | 한글 문서 관례로 그대로 둔다 |

## 5. 기본 함수 (자동 직립)

`sin cos tan cot sec cosec csc arcsin arccos arctan sinh cosh tanh coth log ln lg exp Exp det gcd mod max min lim Lim` 그리고 `if for and hom ker deg arg dim Pr or`. 단 §4 첫 두 줄 때문에 변환기는 `rm … it`로 감싸서 낸다.

## 6. 수식 개체 속성 (HWPX)

- `<hp:equation baseUnit="1000">`: 글자 크기 pt×100. `textColor`, `font="HancomEQN"`.
- 글자처럼 취급: `<hp:pos treatAsChar="1">`. 본문 속 수식은 `outMargin` 좌우를 약 170으로 줘서 한글과 붙지 않게 한다.
- `hp:sz`의 width/height/baseLine은 한컴이 열거나 저장할 때 다시 계산하지 않는다. COM에서 `Properties`의 "String"을 같은 값으로 다시 넣어야 다시 계산된다 (finalize.py가 처리).
- 수식 매크로(*.json), MathML(*.mml) 불러오기·저장은 편집기 기능이다. 파일 형식에는 영향이 없다.
