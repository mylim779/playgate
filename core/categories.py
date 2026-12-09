# 모델이 구절마다 고르는 category → (층, 항목)
# 층: A 체감(리뷰 단계 다수결) / C 호평 태그 / D 주의점. S(구조·비중)는 CSV에서만 채운다.
CAT_TO_ITEM = {
    "난이도": ("A", "난이도"),
    "입문장벽": ("A", "입문 장벽"),
    "성장/반복": ("A", "성장·반복"),
    "피로도": ("A", "피로도"),
    "시청각": ("C", "시청각"),
    "스토리": ("C", "스토리 호평"),
    "콘텐츠": ("C", "콘텐츠"),
    "몰입중독": ("C", "몰입·중독성"),
    "힐링편안": ("C", "힐링·편안함"),
    "과금/가격": ("D", "과금·가격"),
    "운영/업데이트": ("D", "운영·업데이트"),
    "기술/안정성": ("D", "기술·안정성"),
    "접근성/플랫폼": ("D", "접근성·플랫폼"),
    "유저매너": ("D", "유저 매너"),
    "밸런스/공정성": ("D", "밸런스·공정성"),
}
CONTROL_CAT = "조작감편의"   # 긍정이면 조작감 호평(C), 그 외는 조작 편의(D)
OTHER_CATEGORIES = {"구조정보", "종합평가", "해당없음"}
VALID_CATEGORIES = set(CAT_TO_ITEM) | {CONTROL_CAT} | OTHER_CATEGORIES
STRENGTH_CATS = {"난이도", "입문장벽", "성장/반복", "피로도"}

ITEMS = [
    ("A", "난이도"), ("A", "입문 장벽"), ("A", "성장·반복"), ("A", "피로도"),
    ("S", "경쟁"), ("S", "전투·액션"), ("S", "소셜 의존"), ("S", "협동 조율"),
    ("S", "플레이 호흡"), ("S", "시간 압박"), ("S", "실패 부담"), ("S", "조작 정밀도"),
    ("S", "전략·계획"), ("S", "서사·스토리"), ("S", "탐험·발견"), ("S", "창작·자유도"),
    ("S", "퍼즐·문제해결"), ("S", "공포·긴장"), ("S", "재플레이"),
    ("C", "시청각"), ("C", "스토리 호평"), ("C", "콘텐츠"), ("C", "몰입·중독성"),
    ("C", "힐링·편안함"), ("C", "조작감 호평"),
    ("D", "과금·가격"), ("D", "운영·업데이트"), ("D", "기술·안정성"),
    ("D", "접근성·플랫폼"), ("D", "조작 편의"), ("D", "유저 매너"), ("D", "밸런스·공정성"),
]

AXES = [k for layer, k in ITEMS if layer in ("A", "S")]
TAGS = [k for layer, k in ITEMS if layer == "C"]
WARNINGS = [k for layer, k in ITEMS if layer == "D"]


def bucket_of(aspect: dict):
    """구절 하나가 어느 항목(층, 이름)에 속하는지. 판정에 쓰지 않는 구절이면 None."""
    if len(aspect["expression"].replace(" ", "")) < 5:
        return None
    cat = aspect.get("category")
    if cat == CONTROL_CAT:
        if aspect["polarity"] == "긍정":
            _t = aspect["topic"] + " " + aspect["expression"]
            ui_only = any(k in _t.lower() for k in ("인터페이스", "ui", "ux", "메뉴", "직관", "편의성", "단축키", "인벤토리", "자막"))
            feel = any(k in _t for k in ("조작감", "손맛", "타격", "조작", "컨트롤", "키감", "움직임"))
            return None if (ui_only and not feel) else ("C", "조작감 호평")
        return ("D", "조작 편의")
    return CAT_TO_ITEM.get(cat)