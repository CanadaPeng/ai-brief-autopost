# ai-brief-autopost

Instagram **@ai.in.brief** ("AI News Daily Brief") 카드뉴스 자동 업로드.
AI 뉴스 1개를 골라 영어 카드 3장(표지 / 핵심 3줄 / Why it matters)을 만들고 인스타에 캐러셀로 올립니다.

## 동작 방식
1. **뉴스 수집** – 공식 블로그(OpenAI, Google, DeepMind, NVIDIA, Microsoft, Hugging Face, AWS)와 TechCrunch, The Verge의 RSS (`autopost/config.py`)
2. **기사 선택 + 문구 작성** – Claude가 오늘의 기사 1개를 고르고 헤드라인·카테고리·핵심 3줄·캡션·해시태그 작성
3. **카드 생성** – 1080x1350, 사진 + 하단 어두운 그라데이션 + 흰색 굵은 헤드라인, 상단 `AI TREND`, 카테고리 필
4. **게시** – Instagram 콘텐츠 게시 API로 캐러셀 업로드

### 이미지 규칙
- 사진 1장은 최대 2페이지까지만 사용(같은 사진이 연달아 나오지 않게). 모자라면 자동 생성 배경을 씁니다.
- 마지막 계정 홍보 페이지는 항상 같은 브랜드 배경입니다.

### 이미지 저작권 규칙
- 회사 **공식** 기사일 때만 그 회사의 대표(보도용) 이미지를 쓰고 `Image: 회사명`을 표기합니다.
- 언론사 기사(TechCrunch 등)의 사진은 **절대 쓰지 않고**, 자동 생성한 추상 배경을 씁니다.

### 이미지 호스팅 (둘 중 하나 필요)
인스타 API는 파일 업로드가 아니라 **공개 이미지 URL**만 받습니다. 이 저장소가 비공개면 카드 URL이 외부에서 열리지 않습니다.
- **A. 이 저장소를 공개로 전환** (추가 설정 없음) – 카드를 `raw.githubusercontent.com`에서 바로 제공. Secrets는 공개 저장소에서도 노출되지 않습니다.
- **B. 이미지 전용 공개 저장소 추가** – 이 저장소는 비공개 유지. 공개 저장소(예: `ai-brief-cards`)를 만들고
  Variable `IMAGE_REPO`=`계정/ai-brief-cards`, Secret `IMAGE_REPO_TOKEN`(그 저장소만 Contents 읽기/쓰기 권한의 fine-grained 토큰) 추가.

## 검토 모드 (기본값)
- 매일 **08:17, 19:17 (KST)** 무렵 에 초안을 만들고, 저장소에 `[검토] 헤드라인` 이슈가 열립니다.
- 이슈에 **`approved` 라벨**을 붙이면 바로 인스타에 게시되고 이슈가 닫힙니다.
- 마음에 안 들면 이슈를 그냥 닫으면 됩니다.

## 자동 모드로 전환
Settings → Secrets and variables → Actions → **Variables** 에서 `AUTO_PUBLISH` = `true` 추가.
(되돌리려면 삭제하거나 `false`)

## 필요한 Secrets
| 이름 | 용도 |
|---|---|
| `IG_ACCESS_TOKEN` | 인스타 게시 토큰 |
| `IG_USER_ID` | 인스타 계정 ID |
| `CLAUDE_CODE_OAUTH_TOKEN` | Claude 구독으로 기사 선택·문구 작성 (PC 터미널에서 `claude setup-token` 실행 후 나온 값) |
| `ANTHROPIC_API_KEY` | (선택) 구독 대신 유료 API 키를 쓸 때만 |
| `IMAGE_REPO_TOKEN` | (호스팅 B안일 때만) |

선택 Variable: `LLM_MODEL` (기본 `claude-opus-5-5`).

### `CLAUDE_CODE_OAUTH_TOKEN` 만들기 (PC에서 1회)
1. Claude Code 설치: `npm install -g @anthropic-ai/claude-code`
2. `claude setup-token` 실행 → 브라우저에서 Claude 계정 로그인 → 터미널에 토큰이 표시됨 (약 1년 유효)
3. 저장소 Settings → Secrets → Actions → New secret, 이름 `CLAUDE_CODE_OAUTH_TOKEN`에 붙여넣기

## 수동 실행
- **Actions → Create post → Run workflow** : 지금 초안 만들기 (`publish_now` 체크 시 바로 게시)
- **Actions → Test setup → Run workflow** : 샘플 카드, 인스타 로그인, 호스팅을 게시 없이 점검
- 로컬 디자인 확인: `pip install -r requirements.txt && python -m autopost.draft --sample` → `drafts/sample/`

## 구성
```
autopost/config.py     설정 (피드, 브랜드, 모델)
autopost/news.py       RSS 수집, 기사 본문/공식 이미지
autopost/writer.py     Claude로 기사 선택 + 문구 작성
autopost/render.py     카드 이미지
autopost/hosting.py    임시 공개 URL
autopost/instagram.py  인스타 캐러셀 게시
autopost/draft.py      초안 생성 (drafts/<id>/)
autopost/publish.py    초안 게시
data/history.json      중복 방지 기록
```
폰트: Inter (SIL OFL 1.1, `assets/fonts/OFL.txt`)
