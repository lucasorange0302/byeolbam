# 🛡️ 개발자 전용 창 — Supabase 계약 (2026-12-09 적용 완료)

PARALLAX v3.115 의 `dev.js` 가 쓰는 표·함수입니다. 2026-12-09 에 남현님이
Supabase(`plwiefzmfqsfsriohzpd`)에 직접 만들어 두었고, 이 문서는 **클라이언트가
기대하는 모양**을 적어 둔 것입니다(다른 프로젝트를 만들 때 참고).

## 1. 기록 표 (익명 INSERT 허용 · SELECT 는 관리자만)

### `public.site_visits`
| 컬럼 | 값 | 설명 |
|---|---|---|
| `session_id` | text | 탭 세션마다 새 UUID(`sessionStorage: bw.dev.sid`) |
| `visitor_key` | text | 브라우저마다 고정 UUID(`localStorage: bw.vid.v1`) — UV 집계 기준 |
| `device_type` | text | `mobile` · `tablet` · `desktop` |
| `screen_mode` | text | 사용자가 고른 판 `mobile` · `desktop` |
| `tab` | text | 그때 보던 화면(`live`, `today`, …) |
| `user_id` | uuid null | 로그인했을 때만 |

### `public.site_events`
| 컬럼 | 값 |
|---|---|
| `session_id` | text |
| `event_type` | `tab` (화면 전환) · `feature` (AI·퀴즈·Gaia 조회 등) |
| `event_name` | `today`, `live`, `catalog`, `learn`, `news`, `archive`, `records`, `calc`, `quiz`, `sites`, `board`, `mysky`, `ai`, `gaia_lookup`, `manual` … |
| `device_type` | `mobile` · `tablet` · `desktop` |

## 2. 관리자 전용 RPC (`lucasorange@naver.com` JWT 만 통과)

### `dev_dashboard_stats(p_days_back int)` → jsonb
```json
{ "total_v": 640, "total_u": 210, "today_v": 13, "today_u": 6,
  "daily":    [{ "day": "2026-12-09", "v": 13, "u": 6 }],
  "hourly":   [{ "hr": 0, "v": 0 }, "… 0~23시"],
  "devices":  [{ "k": "mobile", "c": 42 }, { "k": "tablet", "c": 7 }, { "k": "desktop", "c": 21 }],
  "features": [{ "k": "live", "c": 96 }] }
```
- 빈 날짜·빈 시간대는 **클라이언트가 0으로 채웁니다**(7·14·30일 연속 그래프).
- 관리자 JWT 가 아니면 `P0001 forbidden`(HTTP 400) — 화면은 「관리자 세션이 아닙니다」로 안내합니다.

### `dev_user_directory()` → jsonb (배열)
```json
[{ "id": "uuid", "email": "…", "nick": "…",
   "created_at": "2026-12-01T10:00:00Z", "last_sign_in_at": "2026-12-09T05:10:00Z",
   "posts": 4, "photos": 2 }]
```
- `auth.users` 는 브라우저에서 읽을 수 없으므로 이 함수가 서버에서 모아 줍니다(최대 200명, 최근 로그인 순).
- `email` 이 빠져 있어도 화면은 닉네임으로 표시합니다.

## 3. 클라이언트 기록 규칙 (`dev.js`)
- **방문**: 탭 세션당 1행(`sessionStorage` 중복 방지). 새로고침은 같은 세션 → 다시 세지 않음.
- **화면·기능**: 같은 세션에서 같은 이름은 1행. `views.js` 가 보내는 `parallax:view` 사건을 받습니다.
- **Gaia 정밀 조회**: `/api/gaia` 요청을 감지해 `gaia_lookup` 기능으로 1행.
- **자동 검사·개발자 자신은 남기지 않음**: `navigator.webdriver`(Playwright) 는 제외, 개발자 계정 방문은 기본 제외
  (상태·디버그 탭에서 켜고 끌 수 있음).
- 네트워크·권한 실패는 조용히 무시 — 기록이 안 되어도 사이트 동작에는 영향이 없습니다.

## 4. 확인 방법
```bash
KEY='<anon key>'
# 관리자 함수는 익명 키로 부르면 forbidden 이어야 정상
curl -s -X POST "https://plwiefzmfqsfsriohzpd.supabase.co/rest/v1/rpc/dev_dashboard_stats" \
  -H "apikey: $KEY" -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -d '{"days_back":14}'
# → {"code":"P0001", … "message":"forbidden"}
```
