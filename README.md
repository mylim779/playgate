# 플레이게이트 (Playgate)

일상적인 표현으로 게임 취향을 말하면, 실제 리뷰를 근거로 맞는 게임을 추천하는 AI 게임 탐색 서비스.

- 웹: https://playgate.streamlit.app/ (로그인 없이 바로 사용)

## 무엇을 하는가

"롤토체스 같은데 덜 짜증 나는 게임", "잠들기 전 20분 정도 할 게임"처럼 장르나 태그로 옮기기
어려운 요청을 받는다. 의미가 갈리는 표현만 확인 질문으로 좁힌 뒤, Steam 리뷰에서 만든
경험 특성 판정표와 대조해 추천 이유, 주의점, 실제 리뷰 문장, 스토어 링크를 함께 보여 준다.

게임 선정은 LLM이 하지 않는다. 순위는 규칙 기반 매칭이 계산하고, LLM은 요청 해석과
확인 질문, 설명 생성만 맡는다. 그래서 모든 추천 이유를 판정표 항목과 리뷰 문장까지
거슬러 올라가 확인할 수 있다.

## 기술

- Streamlit 1.68 — 화면과 서버를 한 앱으로 구현
- Claude Haiku 5.5 (LangChain) — 요청 해석, 확인 질문, 추천 설명
- ko-sroberta-multitask (768차원) — 리뷰 근거 검색 (RAG)
- 판정표·구조 정보·리뷰 벡터는 JSON, CSV, NPZ 파일로 저장 (별도 DB 없음)
- 게임 20개, Steam 리뷰 약 2,000건

## 실행 방법

```bash
git clone https://github.com/mylim779/playgate.git
cd playgate
pip install -r requirements.txt
```

저장소에는 API 키가 들어 있지 않다. 폴더에 `.env` 파일을 만들고 다음을 넣는다.

```
ANTHROPIC_API_KEY=발급받은_키
```

```bash
streamlit run app.py
```

## 폴더 구조

```
app.py        화면 (게임 탐색 / 추천 게임 / 내 취향)
core/         llm 요청 해석·확인 질문 / matching 점수·정렬 / retrieval 근거 검색
              explain 설명 생성 / structure, categories, schemas, meta
scripts/      리뷰·메타 수집, 경험 요소 추출, 판정표 생성, 평가 실행
data/         판정표, 구조 정보(structure.csv), 리뷰 벡터, 평가 자료
```

## 환경 변수

- `ANTHROPIC_API_KEY` (필수)
- `PG_NO_RAG=1` — 메모리가 부족할 때 리뷰 근거 검색만 끄고 추천은 계속 동작


## 주의

- API 키는 `.env` 또는 배포 환경의 Secrets로만 주입하며 저장소에 올리지 않는다.
- Steam 리뷰 원문은 저장소에 포함하지 않는다. 서비스에는 근거 문장과 출처 링크만 보여 준다.
