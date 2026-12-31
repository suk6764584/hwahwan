"""GenRank.com 지역 주소 ↔ 동네 이름 ↔ 인허가 자료의 주소 앞머리. 그리고 이 작품에서 쓰는 업종.

2026년 7월 광주와 전남이 합쳐져 인허가 자료는 「전남광주통합특별시」로 적는다. 화면에는 GenRank.com 이 쓰는 이름을 그대로 쓴다.
역 이름이 붙은 동네는 구 경계에 걸쳐 있어 옆 구까지 찾는다(신촌, 사당, 건대).
"""

_S, _G, _J = "서울특별시 ", "경기도 ", "전남광주통합특별시 "
_ROWS = f"""seoul-geumcheon|가산|서울|{_S}금천구
seoul-gangnam|강남|서울|{_S}강남구
seoul-gangdong|강동|서울|{_S}강동구
seoul-gangseo|강서|서울|{_S}강서구
seoul-gwangjin|건대|서울|{_S}광진구|{_S}성동구
seoul-guro|구로|서울|{_S}구로구
seoul-nowon|노원|서울|{_S}노원구
seoul-dobong|도봉|서울|{_S}도봉구
seoul-mapo|마포|서울|{_S}마포구
seoul-yangcheon|목동|서울|{_S}양천구
seoul-dongjak|사당|서울|{_S}동작구|{_S}관악구|{_S}서초구
seoul-seocho|서초|서울|{_S}서초구
seoul-seongbuk|성북|서울|{_S}성북구
seoul-seongdong|성수|서울|{_S}성동구
seoul-songpa|송파|서울|{_S}송파구
seoul-gangbuk|수유|서울|{_S}강북구
seoul-gwanak|신림|서울|{_S}관악구
seoul-seodaemun|신촌|서울|{_S}서대문구|{_S}마포구
seoul-yeongdeungpo|영등포|서울|{_S}영등포구
seoul-yongsan|용산|서울|{_S}용산구
seoul-eunpyeong|은평|서울|{_S}은평구
seoul-jung|을지로|서울|{_S}중구
seoul-jongno|종로|서울|{_S}종로구
seoul-jungnang|중랑|서울|{_S}중랑구
seoul-dongdaemun|청량리|서울|{_S}동대문구
busan|부산|부산|부산광역시
busan-seomyeon|서면|부산|부산광역시 부산진구
busan-haeundae|해운대|부산|부산광역시 해운대구
daegu|대구|대구|대구광역시
daegu-suseong|수성구|대구|대구광역시 수성구
incheon|인천|인천|인천광역시
incheon-bupyeong|부평|인천|인천광역시 부평구
incheon-songdo|송도|인천|인천광역시 연수구
gwangju|광주|광주|{_J}동구|{_J}서구|{_J}남구|{_J}북구|{_J}광산구
gwangju-sangmu|상무지구|광주|{_J}서구
daejeon|대전|대전|대전광역시
daejeon-dunsan|둔산|대전|대전광역시 서구
ulsan|울산|울산|울산광역시
sejong|세종|세종|세종특별자치시
gg-gwangmyeong|광명|경기|{_G}광명시
gg-guri|구리|경기|{_G}구리시
gg-gimpo|김포|경기|{_G}김포시
gg-namyangju|다산|경기|{_G}남양주시
gg-dongtan|동탄|경기|{_G}화성시
gg-bucheon|부천|경기|{_G}부천시
gg-bundang|분당|경기|{_G}성남시 분당구
gg-gunpo|산본|경기|{_G}군포시
gg-suwon|수원|경기|{_G}수원시
gg-siheung|시흥|경기|{_G}시흥시
gg-ansan|안산|경기|{_G}안산시
gg-yongin|용인|경기|{_G}용인시
gg-uijeongbu|의정부|경기|{_G}의정부시
gg-ilsan|일산|경기|{_G}고양시
gg-paju|파주|경기|{_G}파주시
gg-anyang|평촌|경기|{_G}안양시
gg-pyeongtaek|평택|경기|{_G}평택시
gg-hanam|하남|경기|{_G}하남시
gangneung|강릉|강원|강원특별자치도 강릉시
wonju|원주|강원|강원특별자치도 원주시
chuncheon|춘천|강원|강원특별자치도 춘천시
cheongju|청주|충북|충청북도 청주시
asan|아산|충남|충청남도 아산시
cheonan|천안|충남|충청남도 천안시
iksan|익산|전북|전북특별자치도 익산시
jeonju|전주|전북|전북특별자치도 전주시
mokpo|목포|전남|{_J}목포시
suncheon|순천|전남|{_J}순천시
yeosu|여수|전남|{_J}여수시
gumi|구미|경북|경상북도 구미시
pohang|포항|경북|경상북도 포항시
gimhae|김해|경남|경상남도 김해시
yangsan|양산|경남|경상남도 양산시
jinju|진주|경남|경상남도 진주시
changwon|창원|경남|경상남도 창원시
jeju|제주|제주|제주특별자치도"""
REGIONS = {r[0]: dict(name=r[1], sido=r[2], areas=r[3:]) for r in (x.split("|") for x in _ROWS.split("\n"))}
WIDE = {
    "busan",
    "daegu",
    "incheon",
    "gwangju",
    "daejeon",
    "ulsan",
    "jeju",
}  # 안에 더 좁은 동네가 따로 있는 곳. 같은 가게가 둘 다 나오면 좁은 쪽에 둔다
# 물어본 이름이 구나 시의 한 곳뿐인 동네(을지로, 신촌, 일산 …). 여기서 이름이 안 나왔다고 그 구의 가게를 모른다고 하지 않는다
SPOT = {k for k, r in REGIONS.items() if r["name"] not in "".join([r["sido"], *r["areas"]]).replace(" ", "")}


def full(key: str) -> str:
    """화면에 적는 행정구역 이름."""
    r = REGIONS[key]
    a = r["areas"][0]
    if a.startswith(_J):
        return {"광주": "광주광역시", "전남": "전라남도"}[r["sido"]] + (
            "" if key == "gwangju" else " " + a[len(_J) :]
        )
    return a


# GenRank.com 업종 주소 → (화면에 적는 업종, 인허가 업종, 단골집 찾기의 묶음). 단골이 있는 업종만 쓴다. 병의원, 법률, 금융은 광고를 따로 정한 법이 있어 뺀다
LEAVES = {
    "places-dining-korean": ("한식당", "식당", "식당"),
    "places-dining": ("식당", "식당", "식당"),
    "places-cafes": ("카페", "카페", "카페"),
    "places-dining-chinese": ("중식당", "식당", "식당"),
    "places-dining-japanese": ("일식당", "식당", "식당"),
    "places-dining-western": ("양식당", "식당", "식당"),
    "services-beauty-hair": ("미용실", "미용실", "미용실"),
    "services-beauty-nails": ("네일샵", "네일샵", "네일샵"),
}
