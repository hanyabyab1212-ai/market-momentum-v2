# MARKET MOMENTUM v2

미국 시장과 한국 상장 ETF의 모멘텀을 같은 산식과 상태 진단으로 비교하는 대시보드입니다. 화면 상단에서 미국 시장/한국 시장을 전환할 수 있습니다.

## 바로 보기
`demo.html`을 브라우저에서 열면 인터넷 없이 작동하는 가상 데이터 대시보드입니다. 실제 시장 데이터가 아닙니다.

## 실제 데이터 갱신 (Windows PowerShell)
Python 3.11 이상이 설치된 상태에서 ZIP 압축을 푼 폴더를 열고 다음을 실행합니다.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe momentum.py
Start-Process docs/index.html
```
이후에는 `momentum.py`를 다시 실행하면 `docs/index.html`이 갱신됩니다. Yahoo Finance 다운로드 및 실제 데이터 결과는 제작 환경의 인터넷 제한으로 검증하지 못했습니다. Yahoo Finance의 조정종가를 사용하며, 미국 동부시간 16:30 이전에는 당일 데이터를 제외합니다. 장 마감일 최신성은 단순 달력 일수로 검사하므로 휴장/데이터 지연 시 확인이 필요합니다. 다운로드 실패 또는 과도한 누락 시 기존 페이지를 유지합니다. 일부 ETF 제외 시 페이지에 표시됩니다.

직접 공급한 조정종가 CSV도 사용 가능합니다: `python momentum.py --csv prices.csv` (Date, SPY, BIL 및 universe.csv 티커 열, 최소 25개월, 권장 3년). 날짜는 미국 거래일, 가격은 양수, 오름차순. 미래 가격이나 시장 전망은 포함하지 않습니다.

## 자동 갱신
GitHub 저장소에 프로젝트를 올리고 Actions를 허용한 뒤 Settings > Pages > Deploy from a branch > main /docs를 선택합니다. 포함된 워크플로는 미국 거래일 이후 한국시간 화~토 07:37(UTC 22:37 월~금)에 실행되도록 설정했습니다. 수동 실행도 가능합니다. GitHub의 예약 작업 지연 및 저장소 권한이 발생할 수 있습니다. 실제 배포나 작업 등록은 하지 않았습니다. Windows에서는 `update_windows.bat`을 작업 스케줄러에서 실행할 수도 있습니다.

산업 이슈 기사 수집은 Reuters, Bloomberg, Financial Times, Wall Street Journal, DigiTimes, TrendForce, The Information, 한국경제, 매일경제를 우선 대상으로 합니다. 사용자가 전달한 링크 중 DigiTimes는 `digitimes.com`, TrendForce는 `trendforce.com`, The Information은 `theinformation.com`이 정확한 주소입니다. 기사 접근 제한이나 번역 실패 시 해당 기사는 제외하고, 임의의 내용을 생성하지 않습니다.

## 방법론
- 11개 섹터, 34개 미국 중심 산업/테마 후보 및 24개 글로벌 테마 후보를 분리합니다. 미국 중심은 운용사 구성 종목 국가 비중 실사 전 후보이며 엄격한 미국 기업 전용은 아닙니다. 테마 간 편입 종목 중복 가능.
- 각 집단별 3/6/9/12개월 총수익률 횡단면 z-score 합산, ±3 절사. SPY/BIL은 순위 제외. 진입 상위 20%, 유지 35% 및 BIL 상회, 하위는 대칭. 순위 경계는 올림. 주별 재구성에서 처음 관찰 이전 상태는 알 수 없음.
- 4/13/26/52주 상·하위 유지율, 점수/순위 이력, 4주 점수 Shapley 분해, 상태 분류, 3/6개월 횡보 모의. 횡보는 BIL 포함 모든 조정가격 고정(미래 이자 없음) 가정입니다.
- 임계값은 연구 가설이며 실제 투자 성과 백테스트 미검증. 현재 유니버스로 과거 이력을 재구성하므로 생존편향/구성 변경의 영향 존재. 상위/하위 상태는 주별 관측을 기준으로 판정합니다.
