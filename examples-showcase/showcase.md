---
preset: report
title: 고분자 전해질막 연료전지의 분극 특성과 효율
subtitle: 종합 시연 문서 — 스킬의 모든 기능
cover: {과목: 에너지공학실험, 담당 교수: 김교수, 조: 3조, 학번: 2025-00000, 이름: 홍길동, 제출일: 2026. 12. 18.}
abstract: |
  고분자 전해질막 연료전지(PEMFC) 단위 전지의 분극 곡선을 측정하고, 활성화·저항·농도 손실을 분리하는 모형으로 맞춤하였다. 최대 전력 밀도는 \SI{0.58}{W/cm^2}, 정격점 전압 효율은 약 \SI{42}{\percent}였다.
keywords: [연료전지, 분극 곡선, 타펠 식, 효율]
header: 에너지공학실험 · 연료전지 결과 보고서
toc: 2
lof: true
lot: true
---

# 서론 {#sec:intro}

연료전지는 연료의 화학 에너지를 연소 없이 전기 에너지로 바꾸는 장치이다[@larminie; @obrien]. 수소와 산소가 만나 물이 되는 전체 반응은 \ce{2H2 + O2 -> 2H2O}이고, 이 반응의 표준 깁스 에너지 변화가 전지의 이론 전압을 정한다.[^gibbs] 이 보고서는 @sec:theory에서 분극 모형을, @sec:method에서 실험 방법을, @sec:result에서 결과를 다룬다.

[^gibbs]: \SI{25}{\celsius}에서 $\Delta G^\circ = \SI{-237.1}{kJ/mol}$이므로 $E^\circ = -\Delta G^\circ / 2F = \SI{1.229}{V}$이다.

이 실험의 목표는 다음과 같다.

1. 분극 곡선을 측정하여 **세 가지 손실 영역**을 구분한다.
2. 모형 맞춤으로 교환 전류 밀도 $i_0$와 내부 저항 $R$을 구한다.
   - 맞춤은 최소제곱법으로 한다.
   - 불확도는 잔차로부터 추정한다.
3. 전력 밀도와 *전압 효율*을 계산한다.

> 연료전지의 성능은 결국 "얼마나 적게 잃느냐"의 문제이다. — 실험 지침서 중에서

# 이론 {#sec:theory}

## 전극 반응

![연료전지 단위 전지의 구조](cell.svg){#fig:cell width=45% wrap=right}

단위 전지는 @fig:cell처럼 양극, 고분자 막, 음극이 겹친 구조이다. 양극에는 수소가, 음극에는 공기가 흐르고, 두 전극 사이의 막이 이온의 길이 된다. 전극은 백금 촉매를 얇게 입힌 탄소 천이며, 반응은 촉매·막·기체가 함께 만나는 좁은 경계에서 일어난다.

막은 수소 이온만 통과시키고 전자는 막는다. 막이 마르면 이온 전도도가 떨어지므로 가습이 중요하다.[^nafion] 전자는 외부 회로로 돌아가며 일을 하고, 음극에서 산소, 수소 이온과 만나 물이 된다. 이때 생기는 물은 막을 적시는 데 다시 쓰인다.

[^nafion]: 상용 막(과불소 술폰산 계열)의 전도도는 상대 습도 \SI{100}{\percent}에서 약 \SI{0.1}{S/cm}이다[@larminie, p. 72].

양극과 음극의 반쪽 반응은 다음과 같다.

$$ \ce{H2 -> 2H+ + 2e-} $$ {#eq:anode}

$$ \ce{O2 + 4H+ + 4e- -> 2H2O} $$ {#eq:cathode}

@eq:anode의 수소 이온은 고분자 막을 지나 음극으로 가고, 전자는 외부 회로를 지난다.

## 분극 모형

실제 전압은 개회로 전압 $E_0$에서 세 손실을 뺀 것으로 쓴다.

$$ V(i) = E_0 - A\ln\frac{i}{i_0} - iR - m\,e^{n i} $$ {#eq:model}

각 항이 지배하는 영역은 전류 밀도에 따라 나뉜다.

$$ \eta(i) \approx \begin{cases} A\ln(i/i_0) & i \lesssim 0.15\ \mathrm{A/cm^2} \\ iR & 0.15 < i < 1.2 \\ m\,e^{n i} & i \gtrsim 1.2 \end{cases} $$ {#eq:regime}

@eq:model을 선형 영역에서 정리하면 저항은 기울기로 얻는다.

$$ \begin{aligned} \frac{dV}{di} &= -\frac{A}{i} - R - mn\,e^{n i} \\ &\approx -R \qquad (\text{중간 영역}) \end{aligned} $$ {#eq:slope}

| 기호 | 뜻 | 단위 |
|:--|:--|:--|
| $E_0$ | 개회로 전압 | V |
| $A$ | 타펠 기울기 | V |
| $i_0$ | 교환 전류 밀도 | A/cm² |
| $R$ | 면적 비저항 | Ω cm² |
| $m, n$ | 농도 손실 상수 | V, cm²/A |

Table: 모형에 쓴 기호 {#tbl:sym}

::: box 예제 1 — 타펠 기울기
\SI{80}{\celsius}에서 $A = RT/(2\alpha F)$이고 전달 계수 $\alpha = 0.5$이면 $A = \SI{0.030}{V}$이다. 측정한 $A = \SI{0.045}{V}$는 이보다 커서 음극 반응이 더 느림을 뜻한다.
:::

# 실험 방법 {#sec:method}

## 장치

| 장치 | 사양 | 비고 |
|---|---|---|
| 단위 전지 | 활성 면적 \SI{25}{cm^2} | 사형 유로<br>흑연 분리판 |
| 전자 부하 | 0–\SI{60}{A}, 분해능 \SI{1}{mA} | 정전류 모드 |
| 가습기 | 이슬점 \SI{65}{\celsius} | 양극·음극 각각 |
| 질량 유량계 | H₂ \SI{0.2}{L/min}, 공기 \SI{0.8}{L/min} | 화학량론비 1.5/2.0 |

Table: 실험 장치 {#tbl:equip style=grid}

주: 사양은 제조사 자료이다.

![조립한 단위 전지 사진](photo.png){#fig:photo width=40% rotate=90 crop=11,11,11,11 border}

## 절차

1. 전지를 \SI{65}{\celsius}로 데우고 개회로 전압이 안정될 때까지 기다린다.
2. 전류 밀도를 \SI{0.01}{A/cm^2}부터 높이며 각 점에서 3분 유지한 뒤 전압을 읽는다.
3. 마지막으로 교류 임피던스를 측정한다(@fig:nyq).

# 결과 {#sec:result}

## 분극 곡선과 전력

측정한 분극 곡선과 전력 밀도는 @fig:pol와 같다. @fig:pol-a에서 세 영역이 뚜렷하고, @fig:pol-b에서 전력은 약 \SI{1.2}{A/cm^2}에서 최대이다.

::: figures 분극 곡선과 전력 밀도 {#fig:pol}
![전압](polar.png){#fig:pol-a width=48%}
![전력 밀도](power.png){#fig:pol-b width=48%}
:::

::: csv polar.csv
Table: 분극 측정값 {#tbl:polar}

출처: 3조 측정, 2026. 12. 11.

## 모형 맞춤

@eq:model을 비선형 최소제곱으로 맞춘 결과는 @tbl:fit과 같다. 선형화한 정규 방정식은 행렬로 쓰면

$$ \begin{pmatrix} n & \sum x_k \\ \sum x_k & \sum x_k^2 \end{pmatrix} \begin{pmatrix} a \\ b \end{pmatrix} = \begin{pmatrix} \sum y_k \\ \sum x_k y_k \end{pmatrix} $$ {#eq:normal}

이다.[^fit]

[^fit]: 실제 맞춤은 다섯 모수를 동시에 움직이는 레벤버그–마쿼트 방법으로 하였고, @eq:normal은 초깃값을 얻는 데만 썼다.

| 모수 | 측정 조건 | << | 문헌값 |
| ^^ | \SI{65}{\celsius} | \SI{80}{\celsius} | ^^ |
|:--|--:|--:|--:|
| $E_0$ (V) | 1.02 | 1.01 | 1.0–1.05 |
| $A$ (V) | 0.045 | 0.041 | 0.03–0.06 |
| $i_0$ (mA/cm²) | 4.0 | 5.2 | 1–10 |
| $R$ (Ω cm²) | 0.18 | 0.16 | 0.1–0.3 |

Table: 모형 맞춤 결과 {#tbl:fit}

## 효율

전압 효율은 고위발열량 기준 열중성 전압 \SI{1.48}{V}에 대한 비로 정의한다.

$$ \eta_V = \frac{V}{1.48\ \mathrm{V}} \times 100\,\% $$ {-}

정격점 \SI{0.8}{A/cm^2}에서 $V = \SI{0.63 \pm 0.01}{V}$이므로 $\eta_V = \SI{42 \pm 1}{\percent}$이다. 불확도는

$$ \frac{\delta\eta_V}{\eta_V} = \sqrt{\left(\frac{\delta V}{V}\right)^2 + \left(\frac{\delta E_\mathrm{tn}}{E_\mathrm{tn}}\right)^2} $$ {#eq:unc}

로 전파하였다[@taylor, 3장].

![교류 임피던스 나이퀴스트 선도](nyquist.pdf){#fig:nyq width=55%}

@fig:nyq의 고주파 절편 \SI{0.18}{\ohm\,cm^2}은 @tbl:fit의 $R$과 일치한다.[^e:hfr]

[^e:hfr]: 고주파 절편은 막 저항과 접촉 저항의 합이다. 이 일치는 분극 곡선의 중간 영역 기울기가 거의 순수한 저항 손실임을 뒷받침한다.

# 결론 {#sec:conclusion}

- 분극 곡선에서 활성화·저항·농도 손실 영역을 구분하였다.
- 모형 맞춤으로 $i_0 = \SI{4.0}{mA/cm^2}$, $R = \SI{0.18}{\ohm\,cm^2}$을 얻었다.
- 최대 전력 밀도는 \SI{0.58}{W/cm^2}, 정격점 효율은 \SI{42}{\percent}였다.[^e:next]

[^e:next]: 다음 실험에서는 가습 조건을 바꿔 막 저항의 변화를 볼 계획이다.

::: references
[@larminie] J. Larminie and A. Dicks, *Fuel Cell Systems Explained*, 2nd ed., Wiley, 2003.
[@obrien] R. O'Hayre, S.-W. Cha, W. Colella, and F. B. Prinz, *Fuel Cell Fundamentals*, 3rd ed., Wiley, 2016.
[@taylor] J. R. Taylor, *An Introduction to Error Analysis*, 2nd ed., University Science Books, 1997.
:::

\appendix

# 원자료 처리

모든 점의 전력 밀도는 $p_k = i_k V_k$로 계산하였다. 효율의 최댓값은

$$ \eta_\mathrm{max} = \frac{E_0}{1.48} = 0.69 $$ {#eq:etamax}

이며, 실제 운전점은 @eq:etamax보다 훨씬 낮다.

| 구간 | 점 수 | 평균 잔차 (mV) |
|---|---|---|
| 활성화 | 4 | 3.1 |
| 저항 | 12 | 2.4 |
| 농도 | 4 | 5.8 |

Table: 구간별 잔차 {#tbl:resid}
