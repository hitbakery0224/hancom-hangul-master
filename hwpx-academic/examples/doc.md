---
preset: paper
title: 빛의 발생과 변환에 관한 발견적 관점
subtitle: 1905년 광양자 논문 해설
authors: ["홍길동 (한국대학교)"]
date: 2026. 12. 16.
abstract: |
  아인슈타인은 흑체 복사의 엔트로피가 이상 기체와 같은 꼴임을 보이고, 빛이 $E = h\nu$의 에너지 덩어리로 이루어져 있다는 가설을 세웠다.
keywords: [광양자, 엔트로피, 흑체 복사]
header: 아인슈타인 교재 · 2장
---

# 서론 {#sec:intro}

맥스웰 이론은 빛을 연속적인 장으로 본다[^1]. 그러나 흑체 복사의 플랑크 공식 @eq:planck은 다른 그림을 암시한다[@planck1901; @einstein1905].

$$
\rho(\nu,T)\,d\nu = \frac{8\pi\nu^2}{c^3}\,\frac{h\nu}{e^{h\nu/kT}-1}\,d\nu
$$ {#eq:planck}

[^1]: 맥스웰의 전자기 이론, 1865년.

## 엔트로피의 부피 의존성

빈의 영역에서 엔트로피는 다음과 같다. 여기서 $V_0$는 처음 부피이다.

$$ S - S_0 = \frac{E}{\beta\nu}\ln\frac{V}{V_0} $$ {#eq:entropy}

식 @eq:entropy를 이상 기체의 식과 비교하면 **놀라운** 결론을 얻는다.

![흑체 복사 스펙트럼](fig.png){#fig:spec width=60%}

@fig:spec은 스펙트럼을 보여 준다.

Table: 실험값과 이론값 비교 {#tbl:cmp}

| 물리량 | 기호 | 값 |
|---|:--:|--:|
| 플랑크 상수 | $h$ | $6.626\times10^{-34}$ J·s |
| 볼츠만 상수 | $k$ | $1.381\times10^{-23}$ J/K |

@tbl:cmp에 정리하였다.

::: box 예제 1
진동수 $\nu = 5\times10^{14}$ Hz인 빛의 광양자 에너지를 구하라.

$$ E = h\nu \approx 3.3\times10^{-19}\ \mathrm{J} $$ {-}
:::

- 첫째, 빛은 덩어리로 흡수된다.
- 둘째, 광전 효과를 설명한다.
  - 문턱 진동수가 존재한다.

> 나는 빛을 에너지 양자의 집합으로 본다.

::: references
[@einstein1905] A. Einstein, "Über einen die Erzeugung und Verwandlung des Lichtes betreffenden heuristischen Gesichtspunkt," *Ann. Phys.* **17**, 132 (1905).
[@planck1901] M. Planck, *Ann. Phys.* **4**, 553 (1901).
:::
