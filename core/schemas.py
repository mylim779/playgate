from pydantic import BaseModel, Field, field_validator


def _to_str(v):
    """모델이 문자열 대신 {'name': ...} 같은 모양으로 보내도 문자열로 바꾼다."""
    if isinstance(v, dict):
        for key in ("name", "axis", "label", "value", "item"):
            if key in v:
                return str(v[key])
        return str(next(iter(v.values()), ""))
    return str(v)


class AxisPref(BaseModel):
    axis: str = Field(description="경험 축 이름 (프롬프트의 경험 축 목록 중 하나)")
    level: str = Field(description="낮음, 중간, 높음 중 하나")
    op: str = Field(default="같음", description="필수 조건일 때만 사용: 같음, 이하, 이상 중 하나")


class StructReq(BaseModel):
    solo: bool = Field(default=False, description="혼자서도 진행할 수 있어야 하면 true")
    coop: bool = Field(default=False, description="다른 사람과 함께 즐길 수 있어야 하면 true")
    time_budget_min: int = Field(default=0, description="한 번에 하려는 시간(분). 언급이 없으면 0")
    finish_hours: int = Field(default=0, description="한 작품을 엔딩까지 끝내고 싶은 시간(시간 단위). 언급이 없으면 0")
    progress: str = Field(default="", description="진행 방식 요구: 완결형, 런반복형, 판반복형, 지속형 중 하나. 없으면 빈 문자열")
    activities: list[str] = Field(default_factory=list, description="원하는 대표 활동 (활동 목록에서만)")

    @field_validator("time_budget_min", "finish_hours", mode="before")
    @classmethod
    def _num(cls, v):
        try:
            return int(v or 0)
        except (TypeError, ValueError):
            return 0

    @field_validator("solo", "coop", mode="before")
    @classmethod
    def _bool(cls, v):
        return bool(v)

    @field_validator("progress", mode="before")
    @classmethod
    def _prog(cls, v):
        return "" if v is None else str(v)

    @field_validator("activities", mode="before")
    @classmethod
    def _acts(cls, v):
        return [_to_str(x) for x in (v or [])]


class ParsedTurn(BaseModel):
    prefer: list[AxisPref] = Field(description="원하는 경험 축과 단계")
    avoid: list[AxisPref] = Field(description="피하고 싶은 경험 축과 단계")
    must: list[AxisPref] = Field(description="반드시 충족해야 하는 필수 조건 (게임이 가져야 할 단계)")
    avoid_warnings: list[str] = Field(description="피하고 싶은 주의점 항목 이름 (문자열 목록)")
    must_avoid_warnings: list[str] = Field(description="절대 안 되는 주의점 항목 이름 (문자열 목록)")
    tags: list[str] = Field(description="중요하게 보는 취향 태그 이름 (문자열 목록)")
    struct: StructReq = Field(default_factory=StructReq, description="게임 구조 조건")
    current_conditions: list[str] = Field(description="축으로 표현되지 않는 이번 조건이나 원문 표현")
    needs_clarification: bool = Field(description="의미가 갈려서 확인이 필요하면 true")
    reset_profile: bool = Field(default=False, description="이전 요청과 무관한 새 게임 찾기이면 true")
    topic: str = Field(default="", description="내부용. 비워 둔다")
    
    @field_validator("reset_profile", mode="before")
    @classmethod
    def _reset(cls, v):
        return bool(v)
    question: str = Field(description="확인 질문 한 문장. 필요 없으면 빈 문자열")
    options: list[str] = Field(description="답변 선택지 2~4개. 없으면 빈 리스트")

    @field_validator("struct", mode="before")
    @classmethod
    def _struct(cls, v):
        return v or {}

    @field_validator("avoid_warnings", "must_avoid_warnings", "tags", "current_conditions", "options", mode="before")
    @classmethod
    def _clean(cls, v):
        return [_to_str(x) for x in (v or [])]