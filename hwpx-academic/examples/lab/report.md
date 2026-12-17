---
preset: report
title: 단진자를 이용한 중력가속도 측정
subtitle: 일반물리학실험 1 결과 보고서
cover: {과목: 일반물리학실험 1, 담당 교수: 김교수, 실험 조: 3조, 학번: 2025-00000, 이름: 홍길동, 제출일: 2026. 12. 18.}
toc: 2
lof: true
lot: true
header: 일반물리학실험 1 · 결과 보고서
---

# 목적 {#sec:goal}

단진자의 주기를 재어 중력가속도 $g$를 구한다.

# 실험 장치 및 방법

길이 $L$을 바꾸며 10회 진동 시간을 세 번 재어 주기 $T$를 구했다[^1].

[^1]: 진폭은 약 5° 이하로 유지했다.

# 이론

작은 진폭에서 주기는 @eq:T이다.

$$ T = 2\pi\sqrt{\frac{L}{g}} $$ {#eq:T}

따라서 $g = 4\pi^2 L / T^2$이고, $L = \SI{0.500}{m}$, $T = \SI{1.42}{s}$이면 $g \approx \SI{9.79}{m/s^2}$이다.

# 결과

::: csv data.csv
:::

Table: 길이별 주기 측정값 {#tbl:data}

@tbl:data의 값으로 그린 그래프가 @fig:res이다.

::: figures 주기와 길이의 관계 {#fig:res}
![길이에 따른 주기](period.png){width=45%}
![$T^2$–$L$ 선형 맞춤](fit.png){width=45%}
:::

| 양 | 값 |
|---|--:|
| $g$ | $\SI{9.81 \pm 0.05}{m/s^2}$ |
| 상대 오차 | $\SI{0.3}{\percent}$ |
| 온도 | $\SI{25}{\celsius}$ |

Table: 결과 요약 {#tbl:sum}

# 결론

@tbl:sum과 같이 $g$는 문헌값과 일치한다. 계산 과정은 @sec:raw에 있다.

\appendix

# 원자료 계산 과정 {#sec:raw}

불확도 전파식은 @eq:err이다.

$$ \frac{\delta g}{g} = \sqrt{\left(\frac{\delta L}{L}\right)^2 + \left(2\frac{\delta T}{T}\right)^2} $$ {#eq:err}
