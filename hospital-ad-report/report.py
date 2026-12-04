"""
data.csv를 읽어서 3가지 리포트를 만드는 스크립트.
  1) 병원별 요약 (hospital_summary.csv + 터미널 표)
  2) 일별 조회수 추이 (daily_views.csv)
  3) 주의 병원 알림 (터미널 출력)

실행 방법:
  cd hospital-ad-report
  python3 report.py
"""

import csv
import unicodedata
from collections import defaultdict

INPUT = "data.csv"
SUMMARY_OUT = "hospital_summary.csv"
DAILY_OUT = "daily_views.csv"


# ─────────────────────────────────────────────────────────────
# 한글 섞인 표를 터미널에서 예쁘게 맞추기 위한 작은 도우미
# (한글은 영문자보다 가로 폭이 넓어서 그냥 정렬하면 삐뚤어져요)
# ─────────────────────────────────────────────────────────────
def display_width(s):
    """터미널에서 차지하는 실제 폭. 한글/한자 한 글자 = 영문 2칸."""
    w = 0
    for ch in str(s):
        if unicodedata.east_asian_width(ch) in ("W", "F"):
            w += 2
        else:
            w += 1
    return w


def pad(s, width, align="left"):
    s = str(s)
    gap = max(0, width - display_width(s))
    return (" " * gap + s) if align == "right" else (s + " " * gap)


# ─────────────────────────────────────────────────────────────
# 1단계: data.csv 읽기
# ─────────────────────────────────────────────────────────────
rows = []
with open(INPUT, encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        r["조회수"] = int(r["조회수"])
        r["신청수"] = int(r["신청수"])
        r["광고비"] = int(r["광고비"])
        rows.append(r)

# 병원이 CSV에 처음 등장한 순서를 그대로 유지 (엑셀 열 순서용)
hospital_order = []
seen = set()
for r in rows:
    if r["병원명"] not in seen:
        seen.add(r["병원명"])
        hospital_order.append(r["병원명"])


# ─────────────────────────────────────────────────────────────
# 2단계: 병원별 합계 계산 → hospital_summary.csv
# ─────────────────────────────────────────────────────────────
summary = {}
for name in hospital_order:
    summary[name] = {"진료과": "", "광고상품": "",
                     "조회수": 0, "신청수": 0, "광고비": 0}

for r in rows:
    s = summary[r["병원명"]]
    s["진료과"] = r["진료과"]
    s["광고상품"] = r["광고상품"]
    s["조회수"] += r["조회수"]
    s["신청수"] += r["신청수"]
    s["광고비"] += r["광고비"]

summary_rows = []
for name, s in summary.items():
    views, applies, cost = s["조회수"], s["신청수"], s["광고비"]
    # 분모가 0일 때 나눗셈 에러 방지
    conversion = (applies / views * 100) if views > 0 else 0
    cpv = (cost / views) if views > 0 else 0
    summary_rows.append({
        "병원명": name,
        "진료과": s["진료과"],
        "광고상품": s["광고상품"],
        "총 조회수": views,
        "총 신청수": applies,
        "총 광고비": cost,
        "전환율(%)": round(conversion, 2),
        "CPV(원)": round(cpv),
    })

# CPV가 낮을수록 "조회 한 번을 싸게 얻었다" = 효율 좋음
summary_rows.sort(key=lambda x: x["CPV(원)"])

# CSV로 저장 (엑셀에서 한글 안 깨지도록 BOM 포함)
summary_fields = ["병원명", "진료과", "광고상품",
                  "총 조회수", "총 신청수", "총 광고비",
                  "전환율(%)", "CPV(원)"]
with open(SUMMARY_OUT, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=summary_fields)
    w.writeheader()
    w.writerows(summary_rows)


# ─────────────────────────────────────────────────────────────
# 3단계: 터미널에 표로 출력
# ─────────────────────────────────────────────────────────────
headers = summary_fields
aligns = ["left", "left", "left", "right", "right", "right", "right", "right"]

def format_row(row):
    return [
        row["병원명"],
        row["진료과"],
        row["광고상품"],
        f"{row['총 조회수']:,}",
        f"{row['총 신청수']:,}",
        f"{row['총 광고비']:,}",
        f"{row['전환율(%)']}",
        f"{row['CPV(원)']:,}",
    ]

# 각 컬럼의 최대 폭 구하기
widths = [display_width(h) for h in headers]
for row in summary_rows:
    for i, v in enumerate(format_row(row)):
        widths[i] = max(widths[i], display_width(v))

print("\n[병원별 요약] CPV 낮은 순 (= 조회 한 번당 광고비가 적은 순, 효율 좋은 순)")
header_line = " | ".join(pad(h, widths[i]) for i, h in enumerate(headers))
print(header_line)
print("-" * display_width(header_line))
for row in summary_rows:
    values = format_row(row)
    print(" | ".join(pad(v, widths[i], aligns[i]) for i, v in enumerate(values)))


# ─────────────────────────────────────────────────────────────
# 4단계: 일별 조회수 추이 → daily_views.csv
#        (행=날짜, 열=병원, 값=조회수. 엑셀에서 꺾은선 그래프용)
# ─────────────────────────────────────────────────────────────
daily = defaultdict(dict)   # {날짜: {병원명: 조회수}}
for r in rows:
    daily[r["날짜"]][r["병원명"]] = r["조회수"]

dates_order = sorted(daily.keys())

with open(DAILY_OUT, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["날짜"] + hospital_order)
    for d in dates_order:
        w.writerow([d] + [daily[d].get(h, 0) for h in hospital_order])


# ─────────────────────────────────────────────────────────────
# 5단계: 주의 병원 알림
#        마지막 7일 평균 vs 그 이전 7일 평균 → 30% 넘게 떨어졌으면 경고
# ─────────────────────────────────────────────────────────────
last_7 = dates_order[-7:]
prev_7 = dates_order[-14:-7]

alerts = []
for name in hospital_order:
    last_avg = sum(daily[d].get(name, 0) for d in last_7) / len(last_7)
    prev_avg = sum(daily[d].get(name, 0) for d in prev_7) / len(prev_7)
    if prev_avg > 0 and (prev_avg - last_avg) / prev_avg > 0.30:
        drop_pct = (prev_avg - last_avg) / prev_avg * 100
        alerts.append((name, prev_avg, last_avg, drop_pct))

print(f"\n[주의 병원 알림] 최근 7일({last_7[0]}~{last_7[-1]}) 평균 조회수가 "
      f"그 이전 7일({prev_7[0]}~{prev_7[-1]})보다 30% 이상 하락한 병원")
if not alerts:
    print("  없음")
else:
    for name, prev_avg, last_avg, drop_pct in alerts:
        print(f"  - {name}: 이전 7일 평균 {prev_avg:,.0f}회 "
              f"→ 최근 7일 평균 {last_avg:,.0f}회 (▼ {drop_pct:.1f}%)")

print(f"\n저장 완료: {SUMMARY_OUT}, {DAILY_OUT}")
