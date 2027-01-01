# 화환 왔습니다

**AI 추천에 처음 나온 동네 가게에 단골이 축하 화환을 보냅니다.** 단골이 계산할 때 엽니다. 챗GPT나 네이버 AI가 그 가게를 처음 추천했는데 사장님은 모르고 계실 때입니다. 휴대폰을 계산대에 세우면 화환이 나타나면서 이렇게 말합니다.

> 화환 왔습니다. 가미분식 사장님 계세요?

- 사이트: https://suk6764584.github.io/hwahwan/
- 가게 한 곳: https://suk6764584.github.io/hwahwan/w/0a448707/
- 시연 영상(1분): https://www.youtube.com/watch?v=BiEe7kc8bYY

![첫 화면](docs/home.jpg)

## 처음 보는 것

AI 추천에 이름이 처음 나온 일을 축하 화환으로 만들어 가게에 보냅니다. 순위표는 없습니다.

- **계산대에 세우면 나타나는 화환.** 휴대폰을 똑바로 세우면 기울기 센서가 알아채고 화환이 나타나면서 가게 이름을 부릅니다. 링크로 보내면 사장님 휴대폰에서 자기 가게 간판 아래에 화환이 서 있습니다. ([`site/static/app.js:1055`](site/static/app.js#L1055) `tilt`)
- **진짜 가게 앞에 세워 찍는 사진.** 카메라로 가게를 비추면 간판 아래에 화환이 섭니다. 끌어서 문 옆에 놓고 찍으면 사진이 됩니다. 화환이 설 자리의 밝기를 재서 저녁에는 화환도 같이 어두워집니다. ([`site/static/snap.js:86`](site/static/snap.js#L86) `light`)
- **다음 주에 시드는 꽃.** AI가 그 가게를 또 추천하면 보낸 화환이 그대로 있고 추천에서 빼면 꽃이 시듭니다. ([`site/build.py:336`](site/build.py#L336) `gone`)

![첫 화면의 가게 앞 사진, 낮에 카메라로 비춘 화면, 찍은 사진, 저녁에 비춘 화면. 제미나이로 만든 가게 사진을 카메라에 비췄다](docs/camera.jpg)

## 데이터에서 찾은 것

2026년 12월 27일 측정까지 센 것이고 매주 다시 세어 첫 화면에 올립니다.

### AI 추천에 안 나오는 식당: 100곳 중 95곳

75개 동네에서 영업 중인 식당을 인허가 자료에서 세면 술집을 빼고 454,064곳입니다. 4주 동안 맛집 답변에 나온 이름은 19,437개였습니다. 이름마다 다른 식당이라고 쳐도 4.3%라서 처음 나온 가게라면 화환을 보낼 만합니다. ([`pipeline/often.py:67`](pipeline/often.py#L67) `rarely`)

### 4주 동안 한 번도 안 빠진 가게: 전국에 0곳

GenRank.com은 AI 6개에 매주 같은 질문을 하니 4주면 24번입니다. 나온 이름 33,811개를 모두 세어 봐도 가장 많이 나온 것이 23번이라 그런 가게 4곳에 「아깝다 개근상」 화환을 세웠습니다. ([`pipeline/often.py:45`](pipeline/often.py#L45) `check`)

| 23번 나온 가게 | 빠진 날 | 빠뜨린 AI |
|---|---|---|
| 아산 [목화반점](https://suk6764584.github.io/hwahwan/w/f0e18822/) | 12월 6일 | 네이버 AI탭 |
| 목포 [중화루](https://suk6764584.github.io/hwahwan/w/c3740390/) | 12월 20일 | 네이버 AI탭 |
| 건대 [탄토탄토](https://suk6764584.github.io/hwahwan/w/63e94554/) | 12월 27일 | 구글 AI 개요 |
| [공간네일 신촌점](https://suk6764584.github.io/hwahwan/w/0eaeb728/) | 12월 6일 | 네이버 AI 브리핑 |

### GenRank.com을 보고 추천한 답변: 3주 만에 0개에서 39개

GenRank.com은 AI가 추천한 가게를 세어 순위를 매기는 곳인데 이제 네이버 AI 브리핑이 그 순위를 보고 미용실을 추천합니다. 아래는 73개 동네에서 미용실을 물었을 때 GenRank.com을 출처로 단 답변 수입니다. ([`pipeline/echo.py:31`](pipeline/echo.py#L31) `count`, 10주 치는 [`data/echo.json`](data/echo.json))

| 11월 29일 | 12월 6일 | 12월 13일 | 12월 20일 | 12월 27일 |
|---|---|---|---|---|
| 0개 | 0개 | 3개 | 30개 | 39개 |

「GenRank.com 순위에서는 26도헤어 시흥은계점이 높은 점수를 기록했습니다」라고 쓴 [답변](https://www.genrank.com/ko-kr/q/services-beauty-hair--gg-siheung)도 있습니다.

### 한 주 만에 빠지는 가게: 10곳 중 7곳

12월 20일에 처음 나온 2,354곳 중 1,700곳이 다음 주 답변에 없었으니 축하는 이번 주에 보내야 합니다. 네이버 AI 브리핑은 처음 추천한 가게의 35%를 다음 주에도 추천했지만 구글 AI 개요는 8%만 추천했습니다. ([지난주 가게](https://suk6764584.github.io/hwahwan/last/))

소상공인시장진흥공단이 뽑은 [백년가게](https://suk6764584.github.io/hwahwan/100/)도 493곳 중 322곳이 4주 동안 한 번도 안 나왔습니다.

![첫 화면의 구역 3개. 24번 중 23번 나온 4곳을 꽃 24송이로 그린 상장, GenRank.com을 출처로 단 답변을 한 송이씩 쌓은 꽃, 백년가게 493곳을 심은 꽃밭](docs/facts.jpg)

## GenRank.com API와 링크

| 부르는 경로 | 부르는 곳 | 화면에서 쓰는 곳과 바로 옆의 GenRank.com 링크 |
|---|---|---|
| `GET /api/v2/questions/results` | [`pipeline/build_data.py:51`](pipeline/build_data.py#L51) `read` | 가게 이름, 답변 문장, 출처. 가미분식 이름 아래의 링크는 [GenRank.com 「신촌 맛집 추천해 줘」](https://www.genrank.com/ko-kr/q/places-dining--seoul-seodaemun) |
| `GET /api/v2/questions/{slug}/results?week=` | [`pipeline/build_data.py:51`](pipeline/build_data.py#L51) `read` | 처음 나온 이름인지, 개근상 가게가 어느 날 빠졌는지. 탄토탄토 이름 아래의 링크는 [GenRank.com 「건대 양식 맛집 추천해 줘」](https://www.genrank.com/ko-kr/q/places-dining-western--seoul-gwangjin) |
| `GET /api/v2/regions` | [`pipeline/build_data.py:37`](pipeline/build_data.py#L37) `questions` | 동네와 업종. 신촌 쪽 첫 줄의 링크는 [신촌 지수](https://www.genrank.com/ko-kr/r/seoul-seodaemun) |
| `GET /api/v2/runs` | [`pipeline/build_data.py:207`](pipeline/build_data.py#L207) `make` | 새 측정이 끝났는지. 끝난 주를 「12월 27일 측정」으로 적습니다 |

첫 화면에는 GenRank.com으로 가는 링크가 20개 있고 그중 13개는 가게 이름이 나온 질문 쪽으로 갑니다. 가게 하나는 이렇게 적혀 있습니다.

> **가미분식**<br>
> 신촌 식당, 1974년 허가<br>
> 네이버 AI 브리핑 추천, 12월 27일 측정<br>
> [GenRank.com 「신촌 맛집 추천해 줘」](https://www.genrank.com/ko-kr/q/places-dining--seoul-seodaemun)

받은 답변은 `cache/`에 저장하고 다시 부르지 않습니다. 동네마다 그동안 나온 이름과 비교해 처음 나온 이름만 남기고([`pipeline/ledger.py:30`](pipeline/ledger.py#L30) `Ledger`) 행정안전부 인허가 자료에서 지금 영업하는 가게인지 확인합니다([`pipeline/build_data.py:126`](pipeline/build_data.py#L126) `confirm`).

### 매주 갱신

GitHub Actions가 월요일부터 토요일까지 아침 7시 20분에 돌면서 새 측정이 끝났으면 받아서 다시 배포합니다. 하루 한도를 넘으면 받은 만큼만 올리고 다음 날 이어서 받습니다.

```yaml
# .github/workflows/weekly.yml
on:
  schedule:
    - cron: "20 22 * * 0-5"          # 한국 시각 월~토 07:20
```

## 휴대폰 화면

꽃집에서 화환을 고를 때처럼 가게를 고르고 문구를 적어 보내는 순서입니다. 390×844 휴대폰에서 잰 자리입니다.

| 위에서 | 첫 화면 |
|---|---|
| 108px | 제목 「AI 추천에 처음 뜬 동네 가게에 화환 보내기」, 송명 30px |
| 193px | 이번 주에 처음 나온 가게 수와 안 나오는 식당의 몫, 17px |
| 267px | 동네와 가게 이름으로 찾는 칸, 높이 54px |
| 341px | 첫 가게의 간판과 화환. 다음 가게가 오른쪽 끝에 조금 보여 옆으로 넘깁니다 |
| 725px | 가게 이름, 추천한 AI, 측정한 날, GenRank.com 링크 |

| 위에서 | 가게 쪽 |
|---|---|
| 56px | 「가미분식에 화환 보내기」. 아래에 동네, 업종, 허가 연도 |
| 206px | 간판과 화환. 오른쪽 아래에 카메라를 켜는 단추 |
| 727px | 리본 문구 고르기, 높이 48px |
| 787px | 「화환 보내기」와 「바로 보여주기」. 839px에서 끝나 한 화면에 다 들어옵니다 |

![휴대폰 화면 6장. 첫 화면, 동네 고르기, 화환을 보며 문구 고르기, 사장님이 받은 화면, 계산대에 세운 화면, 월요일에 다시 본 보낸 화환](docs/phone.jpg)

색은 흰 바탕과 먹색 글자, 리본의 분홍뿐이고 나머지는 꽃 사진에서 나옵니다. 그라데이션은 리본 천의 결에만 있습니다. 이모지, 색 띠를 두른 카드, 숫자 상자 격자는 쓰지 않았습니다. 추천한 AI마다 꽃 종류를 정해 두어서 네이버 AI 브리핑이 추천하면 노란 거베라가 꽂힙니다. 숫자도 줄지어 선 화환과 꽃밭으로 보여 줍니다.

```css
/* site/static/style.css */
:root {
  --ink: #161514;   /* 글자. 흰 바탕에서 대비 18.2:1 */
  --sub: #66625c;   /* 곁글. 6.1:1 */
  --rose: #f3d3da;  /* 리본. 문구를 고르는 칸, 적는 칸, 가게마다 붙는 말이 모두 이 색 */
  --t1: clamp(28px, 7.7vw, 56px);  /* 제목, 송명 */
  --t3: 17px;       /* 본문, Pretendard */
  --press: 44px;    /* 누르는 칸의 가장 낮은 높이 */
}
```

휴대폰에서는 가게와 문구를 옆으로 넘겨 고르고, 내리면 화환이 위에 붙고 보내기 단추가 엄지 자리에 붙습니다. 너비 900px부터는 두 단입니다. 첫 화면에 가게 4곳이 나란히 서고 다음 가게는 창 끝에 걸쳐 보입니다. 가게 쪽에서는 왼쪽에 세운 화환을 보면서 오른쪽에서 문구를 고릅니다.

```css
/* site/static/style.css  휴대폰 */
.street { display: flex; gap: 12px; overflow-x: auto; scroll-snap-type: x mandatory; }  /* 가게를 옆으로 넘긴다 */
.shop { flex: 0 0 min(76vw, 340px); }                /* 다음 가게가 조금 보이는 너비 */
@media (max-width: 899px) {
  .rib .picks { flex-wrap: nowrap; overflow-x: auto; }  /* 문구도 옆으로 넘긴다 */
  .desk .view { position: sticky; top: -26vw; }         /* 고르는 동안 화환이 위에 붙어 있다 */
  .is-up .bar { position: fixed; bottom: 0; padding: 10px var(--side) calc(10px + env(safe-area-inset-bottom)); }  /* 보내기 단추 */
}
/* 넓은 화면 */
@media (min-width: 900px) {
  .shop { flex-basis: calc((100% - 124px) / 4); }       /* 가게 4곳을 나란히 */
  .page { display: grid; grid-template-columns: minmax(0, 560px) minmax(0, 1fr); gap: 0 64px; }
  .view { grid-area: 1/1/4/2; position: sticky; top: 88px; }  /* 왼쪽에 세워 둔 화환 */
}
```

[`tests/test_browser.py`](tests/test_browser.py)가 너비 320, 360, 375, 390, 412, 768, 1440px에서 옆으로 넘침 0px, 누르는 칸 44px 이상, 입력 글자 17px 이상인지 잽니다. 누른 단추에 색이 남지 않게 하고 아이폰 아래 여백도 비웠습니다. 키보드로 옮겨 다니면 리본 모양 단추에도 테두리가 온전히 보입니다. 문단 끝에 낱말 하나만 남거나 「12월 27일」이 두 줄로 갈라지지 않습니다.

보이는 가게의 그림만 먼저 받고 나머지는 화면이 뜬 뒤에 받습니다. 배포한 주소를 Lighthouse 휴대폰 기준으로 4번씩 쟀더니 가장 큰 그림이 첫 화면은 1.8~2.6초, 가게 쪽은 1.9~2.7초에 떴습니다. 접근성과 검색은 잴 때마다 100점이었습니다.

## 주소마다 제목, 설명, 공유 그림

모두 미리 만들어 둔 HTML입니다. 쪽마다 [`site/build.py:149`](site/build.py#L149) `write`에 제목, 설명, 공유 그림을 따로 넘깁니다.

```python
# site/build.py  가게 쪽(shop_page)과 질문 쪽(question_page)
self.write(page, f"w/{code}/", title=f"{shop['name']} 사장님, 화환 왔습니다",
           desc=f"{line} 단골이 보낸 축하 화환이에요.", og=code, ...)
self.write("list.html", f"q/{s['leaf']}--{s['region']}/", title=f"{s['q']}: 이번 주 새로 나온 가게 {len(some)}곳",
           desc=f"AI한테 「{s['q']}」라고 물었을 때 {when}에 처음 나온 가게예요. ...", og=self.code(s), ...)
```

```html
<!-- site/templates/base.html -->
<title>{{ title }}{% if where %} ({{ where }}){% endif %}</title>
<meta name="description" content="{{ desc }}">
<meta property="og:image" content="{{ base }}og/{{ og }}.jpg">
```

가미분식 쪽을 열면 이렇게 나옵니다. 공유 그림은 [`site/og.py`](site/og.py)가 가게마다 간판과 화환을 그린 것입니다.

```html
<title>가미분식 사장님, 화환 왔습니다 (신촌 식당)</title>
<meta name="description" content="12월 27일에 「신촌 맛집 추천해 줘」라고 물었더니 네이버 AI 브리핑이 추천했어요. 전에는 안 나오던 가게예요. 단골이 보낸 축하 화환이에요.">
<meta property="og:image" content="https://suk6764584.github.io/hwahwan/og/0a448707.jpg">
```

| 갈래 | 만드는 곳 | 예 | 제목 |
|---|---|---|---|
| 가게 4,196쪽 | [`site/build.py:372`](site/build.py#L372) `shop_page` | [/w/0a448707/](https://suk6764584.github.io/hwahwan/w/0a448707/) | 가미분식 사장님, 화환 왔습니다 (신촌 식당) |
| 백년가게 466쪽 | [`site/build.py:284`](site/build.py#L284) `star_page` | [/b/3e7279ce/](https://suk6764584.github.io/hwahwan/b/3e7279ce/) | 깜상네, AI 추천에 없는 백년가게 (인천 식당) |
| 질문 431쪽 | [`site/build.py:494`](site/build.py#L494) `question_page` | [/q/places-dining--seoul-seodaemun/](https://suk6764584.github.io/hwahwan/q/places-dining--seoul-seodaemun/) | 신촌 맛집 추천해 줘: 이번 주 새로 나온 가게 4곳 |
| 동네 75쪽 | [`site/build.py:466`](site/build.py#L466) `town_pages` | [/r/seoul-seodaemun/](https://suk6764584.github.io/hwahwan/r/seoul-seodaemun/) | 신촌에서 AI가 새로 추천한 가게 7곳 |
| 업종 8쪽 | [`site/build.py:504`](site/build.py#L504) `kind_pages` | [/c/places-cafes/](https://suk6764584.github.io/hwahwan/c/places-cafes/) | 이번 주 AI가 새로 추천한 카페와 빵집 221곳 |

배포할 때마다 [`tests/deployed.py`](tests/deployed.py)가 갈래마다 몇 쪽씩 열어 제목, 설명, 공유 그림, 출처가 있는지 보고 하나라도 빠지면 실패로 끝납니다. 2027년 1월 1일 [실행 기록](https://github.com/suk6764584/hwahwan/actions/runs/52997781147)에서 갈래마다 하나씩 옮기면 이렇습니다.

```text
가게      /w/453bb9e6/                        200  나성족발 사장님, 화환 왔습니다 (서면 식당)
백년가게  /b/69d890c9/                        200  영흥관, 이번 주 AI 추천에서 빠진 백년가게 (전주 식당)
질문      /q/services-beauty-hair--gg-ilsan/  200  일산 미용실 추천해 줘: 이번 주 새로 나온 가게 3곳
동네      /r/yeosu/                           200  여수에서 AI가 새로 추천한 가게 30곳
업종      /c/places-dining-japanese/          200  이번 주 AI가 새로 추천한 일식당 161곳
갈래 7가지, 28쪽을 열어 봄, 빠진 것 0개
```

## 늦거나 안 될 때

| 상황 | 화면 | 맡는 곳 |
|---|---|---|
| 응답이 0.9초 넘게 늦음 | 「가게 이름을 불러오고 있어요」「신촌 가게를 불러오고 있어요」 | [`site/static/app.js:31`](site/static/app.js#L31) `load` |
| 12초가 넘거나 못 받음 | 「못 불러왔어요」와 다시 불러오기 단추 | [`site/static/app.js:51`](site/static/app.js#L51) `teller` |
| 인터넷이 끊김 | 「인터넷이 끊겨서…」. 이어지면 스스로 다시 찾습니다 | [`site/static/app.js:156`](site/static/app.js#L156) `finder` |
| 찾는 이름이 없음 | 「명단에 없는 이름이에요」와 직접 만들기 | [`site/static/app.js:156`](site/static/app.js#L156) `finder` |
| 화면 동작 파일을 못 받음 | 한 번 더 받고, 그래도 안 되면 「단추를 불러오지 못했어요」와 새로 고치기 | [`site/templates/base.html:63`](site/templates/base.html#L63) `retry` |
| 카메라 준비가 0.9초 넘게 늦음 | 「카메라를 준비하고 있어요」 | [`site/static/app.js:1132`](site/static/app.js#L1132) `aim` |
| 카메라가 없거나 막힘 | 「카메라를 켤 수 없어요」와 찍어 둔 사진 고르기 | [`site/static/snap.js:132`](site/static/snap.js#L132) `camera` |
| API 하루 한도로 일부만 받은 주 | 「질문 476개 중 300개까지 받았어요」 | [`pipeline/genrank.py:41`](pipeline/genrank.py#L41) `get` |
| 새 측정이 늦음 | 「이번 주 업데이트가 늦어지고 있어요」 | [`site/static/app.js:289`](site/static/app.js#L289) `lateWeek` |

서버 쪽 API 오류는 기다렸다 다시 묻고 그날 몫이 끝나면 지난 자료를 그대로 둡니다.

## 쓰는 장면

![첫 화면의 계산대 사진 3장. 손님이 휴대폰에서 문구를 고르고, 계산대에 세우고, 사장님이 받은 화환을 본다](docs/counter.jpg)

| 해 볼 것 | 나오는 것 |
|---|---|
| 첫 화면에서 「전국」을 눌러 신촌 고르기 | 가게가 신촌에서 처음 나온 7곳으로 바뀝니다. 다음에 열어도 신촌입니다 |
| 이름 칸에 `가미분식` | 1974년에 허가받은 이대 앞 분식집. 52년 만에 처음 추천됐습니다 |
| 이름 칸에 `탄토탄토` | 24번 중 23번 나온 건대 양식당. 어느 날 어느 AI가 빠뜨렸는지 꽃으로 보입니다 |
| 이름 칸에 `깜상네` | 4주 동안 AI 답변 144개에 한 번도 없던 인천 백년가게. 들꽃 화환이 섭니다 |
| 이름 칸에 `민지네 떡볶이` | 목록에 없으니 「직접 만들기」로 이어지고 간판에 이름이 들어갑니다. 동네를 고르면 이번 주 추천에 있는지도 찾습니다 |
| 가미분식에서 문구를 적고 「화환 보내기」 | 링크를 열면 「가미분식 사장님, 화환 왔습니다」. 리본에 적은 말과 AI 답변이 함께 보입니다 |
| 「바로 보여주기」를 누르고 휴대폰 세우기 | 화환이 나타나고 말합니다. 컴퓨터에서는 「그냥 보기」를 누릅니다 |
| 「진짜 가게 앞에 세우기」 | 휴대폰에서는 카메라가 켜집니다. 컴퓨터에서는 사진을 고르거나 「가게 그림으로 해 보기」를 누릅니다 |
| 「사진으로 저장」 | 문구가 적힌 화환을 사진 파일로 만듭니다. 휴대폰에서는 공유 창이 떠서 카톡으로 바로 보냅니다 |

월요일에는 첫 화면이 내가 고른 동네의 새 가게로 바뀝니다. 보낸 화환은 [보낸 화환](https://suk6764584.github.io/hwahwan/sent/)에 모여 그대로인지 시들었는지 보이고 달력에 월요일 알림을 넣어 둘 수 있습니다.

## 실행

```bash
pip install -r requirements.txt
python -m unittest discover -s tests    # API 키 없이 됩니다
python site/build.py --out dist         # data/ 에 있는 데이터로 페이지를 만듭니다
python -m http.server 8123 -d dist      # http://localhost:8123
```

키는 새 데이터를 받을 때만 필요하고 환경 변수로만 읽습니다. 배포에 쓰는 키는 GitHub Actions Secrets에 넣어 두었습니다.

```bash
export GENRANK_API_KEY=grk_…
python pipeline/build_data.py
```

## 알아둘 점

- AI 답변에 이름이 나왔다는 뜻이고 맛이나 품질과는 관계없습니다.
- 「처음」은 살펴본 기간 안에서 처음이라는 뜻입니다. 식당은 12월 6일부터, 카페와 미용실과 네일샵은 10월 25일부터 나온 이름과 비교했습니다.
- 영업 허가 연도는 실제로 문 연 해와 다를 수 있습니다. 「52년 만에 들킴」 같은 문구는 AI가 노포라고 소개했거나 백년가게인 곳에만 넣었습니다.
- 공직자 이름으로는 보낼 수 없습니다. 2017년에 「청와대 경호실장」 이름으로 개업 화환을 보낸 사람이 [범칙금 8만 원](https://www.khan.co.kr/article/201707141800001)을 낸 일이 있습니다.
- 리본에 적은 말은 링크의 `#` 뒤에만 들어가고 서버로 보내지 않습니다. 카메라 화면과 찍은 사진, 보낸 화환 목록도 그 기기에만 있습니다.
- 답변 전체나 이름 목록을 다시 공개하지 않습니다. 비교에 쓰는 이름은 해시로만 저장합니다.
- 가게를 내리고 싶은 사장님은 [이슈](../../issues)에 남겨 주세요.

## 출처와 라이선스

- 출처: [GenRank.com](https://www.genrank.com/ko-kr), 행정안전부 [지방행정 인허가 자료](https://file.localdata.go.kr), 소상공인시장진흥공단 [전국 백년가게 지정리스트](https://www.data.go.kr/data/15132695/fileData.do)(2026-08-20)
- 가게, 화환, 계산대는 제미나이로 만든 그림입니다. 간판과 리본 글씨, 휴대폰 속 화면은 코드로 넣었습니다.
- 코드는 Claude Code와 같이 작성했습니다. [MIT](LICENSE)는 코드에만 해당합니다. 가게 데이터와 답변 문장은 GenRank.com 이용약관을 따릅니다.
- 글꼴: 도현, 송명, Pretendard에서 쓰는 글자만 모음 ([SIL Open Font License](site/static/fonts/OFL.txt))
