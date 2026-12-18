# -*- coding: utf-8 -*-
"""
인스타 운영 도우미 — @ihavebhin 부계정 (비빅데 기말 프로젝트, 2316024)
실행: streamlit run dashboard/app.py   (먼저 README.md의 분석 스크립트 실행)
모든 숫자는 data/raw, data/processed, output/ 의 파일에서 읽는다. 관찰 결과는 '함께 나타났다'로만 쓴다.
"""
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
st.set_page_config(page_title="인스타 운영 도우미", page_icon="📊", layout="wide")

BLUE, ORANGE, GRAY, GREEN, RED = "#2a6fdb", "#f08c2e", "#9aa0a6", "#2e9e5b", "#d64545"
TYPE_KO = {"info": "정보형", "story": "이야기형", "humor": "공감·유머형"}
# 과거 31개 유형은 analysis/eda.py와 같은 분류. 12월 게시물 8개는 제목·대본 기준 Claude 분류(사용자 확인 필요).
INFO = "S02 S03 S04 S05 S06 S09 S10 S11 S14 S15 S20 S31".split()
STORY = "S01 S08 S18 S21 S27 S28 S30".split()
DEC = {"Dghwy5ROeJz": ("E1L", "info"), "DgkVhKuuGqa": ("E1S", "info"),
       "Dgm6kURPFwy": ("E2L", "info"), "DgpfydqOwKK": ("E2S", "info"),
       "DgsD6AtuDXO": ("E3L", "story"), "Dguo2Z8uRnf": ("E3S", "story"),
       "Dg39ROxS3pz": ("D01", "humor"), "Dgxht3nS09B": ("D02", "info")}
TOPIC = {"E1": "파리 스냅", "E2": "옥토버페스트", "E3": "인천공항(공연)"}


# ───────────────────────── 데이터 ─────────────────────────
@st.cache_data
def load():
    reels = pd.read_csv(ROOT / "output/전체릴스_시청분석/전체릴스_정리.csv")
    reels["ID"] = reels["릴스ID"]
    reels["유형"] = np.where(reels["ID"].isin(INFO), "info", np.where(reels["ID"].isin(STORY), "story", "humor"))
    for k, (vid, t) in DEC.items():
        m = reels["key"] == k
        reels.loc[m, "ID"], reels.loc[m, "유형"] = vid, t
    reels["유형"] = reels["유형"].map(TYPE_KO)
    reels["게시일"] = pd.to_datetime(reels["게시일"])
    reels["구분"] = np.where(reels["체험판"], "체험판(실험)", "일반 릴스")
    reels["제목"] = reels["제목 앞 20자"].str.strip()
    reels["저장1000"] = reels["Saves"] / reels["Views"] * 1000
    reels["공유1000"] = reels["Shares"] / reels["Views"] * 1000

    xl = ROOT / "data/실험_수집양식.xlsx"
    exp = pd.read_excel(xl, "실험기록")
    plan = pd.read_excel(xl, "배정표")[["영상ID", "주제", "게시일"]]
    exp = exp.merge(plan, on="영상ID", how="left")
    yt = pd.read_excel(xl, "유튜브기록")
    curve = pd.read_csv(ROOT / "output/유지율_곡선/유지율_곡선.csv")

    raw = (ROOT / "data/raw/인스타에이전트_20261218/전체릴스_인사이트_20261218.csv").read_text(encoding="utf-8-sig")
    fol_lines = [l for l in raw.split("# 계정 팔로워 성별")[1].splitlines()[1:] if l and not l.startswith("#")]
    fol = pd.DataFrame([l.split(",") for l in fol_lines[1:]], columns=fol_lines[0].split(","))
    fol["비율"] = fol["비율"].str.rstrip("%").astype(float)
    fday = pd.read_csv(ROOT / "data/raw/인스타에이전트_20261218/팔로워_일별.csv", parse_dates=["날짜"])
    return reels, exp, yt, curve, fol, fday


reels, exp, yt, curve, fol, fday = load()
CODE_COLS = ["주제", "훅 유형", "첫 3초에 무엇이 나오나(한 줄)", "시리즈 여부", "저장·댓글 유도 문구", "내 해석(왜 잘됐/안됐나)"]
code_path = ROOT / "data/콘텐츠_분류표.xlsx"   # 운영자(나)가 직접 채운 분류. tools/make_분류양식.py로 양식 생성
if code_path.exists():
    codes = pd.read_excel(code_path, sheet_name="분류")[["ID"] + CODE_COLS]
    reels = reels.merge(codes, on="ID", how="left")
else:
    for c_ in CODE_COLS:
        reels[c_] = np.nan
reels["반응1000"] = reels[["Likes", "Comments", "Shares", "Saves"]].sum(axis=1) / reels["Views"] * 1000
n_coded = int(reels["훅 유형"].notna().sum())
nor = reels[~reels["체험판"]].copy()
tri = reels[reels["체험판"]].copy()


def badge(level):
    c = {"높음": GREEN, "중간": ORANGE, "낮음": RED}[level.split("~")[0].split("(")[0].strip()]
    return f"<span style='background:{c};color:white;padding:2px 8px;border-radius:10px;font-size:0.8em'>확신도 {level}</span>"


st.title("📊 인스타 운영 도우미 — @ihavebhin")
st.caption("부계정(독일 다녀온 복학생 일상·여행) 릴스 39개와 45초 vs 15초 실험으로 '다음에 무엇을 올리고, 무엇을 실험할지' 정한다. "
           "데이터 기준: 실험 사전등록 지표 2026-12-10, 전체 릴스 2026-12-18 15:59(게시 후 누적). 관찰 결과는 인과가 아니다.")

tabs = st.tabs(["① 한눈에 보기", "② 시기별 흐름·예측", "③ 내 실험 (45초 vs 15초)", "④ 내 과거 릴스", "⑤ 성공한 영상은 무엇이 달랐나", "⑥ 의사결정 도우미", "⑦ 데이터와 한계"])

# ───────────────────────── ① 한눈에 ─────────────────────────
with tabs[0]:
    c = st.columns(5)
    c[0].metric("분석한 릴스", f"{len(reels)}개", f"일반 {len(nor)} · 체험판 {len(tri)}", delta_color="off")
    c[1].metric("현재 팔로워", f"{int(fday['팔로워'].iloc[-1])}명", f"{int(fday['팔로워'].iloc[-1]-fday['팔로워'].iloc[0]):+d} (30일)")
    c[2].metric("일반 릴스 3초 스킵 중앙값", f"{nor['스킵'].median():.0f}%")
    c[3].metric("체험판 3초 스킵 중앙값", f"{tri['스킵'].median():.0f}%", f"{tri['스킵'].median()-nor['스킵'].median():+.0f}%p", delta_color="inverse")
    c[4].metric("1,000회당 팔로우(일반)", f"{nor['Follows'].sum()/nor.loc[nor['Follows'].notna(),'Views'].sum()*1000:.2f}")

    st.subheader("도달 vs 전환 지도 — 내 릴스는 어디에 있나")
    mp = reels.dropna(subset=["팔로우1000"]).copy()
    mp["표시"] = np.where(mp["체험판"], "체험판", np.where(mp["collab"], "collab", "일반"))
    mp["크기"] = mp["반응1000"].clip(lower=1)
    colr_by = "주제" if mp["주제"].notna().sum() >= 10 else "유형"
    fm = px.scatter(mp, x="Views", y="팔로우1000", size="크기", color=colr_by, symbol="표시", log_x=True, hover_name="제목",
                    hover_data={"ID": True, "스킵": True, "훅 유형": True, "크기": False}, height=480,
                    labels={"Views": "조회(로그)", "팔로우1000": "조회 1,000회당 팔로우"})
    xv, yv = nor["Views"].median(), nor["팔로우1000"].median()
    fm.add_vline(x=xv, line_dash="dot", line_color=GRAY); fm.add_hline(y=yv, line_dash="dot", line_color=GRAY)
    for (x_, y_, t_) in [(xv * 6, mp["팔로우1000"].max() * .95, "도달·전환 모두 높음 → 확장"), (xv * 6, 0.02, "도달만 높음 → 계정 연결 약함"),
                         (xv / 6, mp["팔로우1000"].max() * .95, "전환만 높음 → 니치 충성"), (xv / 6, 0.02, "둘 다 낮음 → 개선 또는 중단")]:
        fm.add_annotation(x=np.log10(x_), y=y_, text=t_, showarrow=False, font=dict(color=GRAY, size=11))
    st.plotly_chart(fm, width="stretch")
    st.caption(f"점선 = 일반 릴스 중앙값(조회 {xv:,.0f}, 팔로우 {yv:.2f}). 점 크기 = 조회 1,000회당 반응(좋아요·댓글·공유·저장). n={len(mp)}(Follows 표시 안 된 collab 2개 제외). "
               "누적값이라 오래된 영상이 조회에 유리하다. collab은 팔로우가 어느 계정으로 갔는지 나눌 수 없다.")

    st.subheader("결론 4가지")
    concl = [
        ("길이(45초 vs 15초)로 운영을 정할 근거는 없었다", "높음(판정 불가라는 사실)",
         "실험: 사전등록 H1 '판단 보류'(저장 4개뿐, 5가지 방법 모두 같음). 과거 릴스: 길이와 3초 스킵 ρ=−0.09, 조회 ρ=+0.22로 뚜렷한 관계 없음.",
         "길이는 제작 편한 쪽으로. 길이를 성과의 근거로 삼지 않는다."),
        ("조회와 가장 강하게 함께 움직인 것은 첫 3초 스킵률", "중간(관찰)",
         "일반 릴스 33개: 스킵률-조회 ρ=−0.77. 스킵 10%p 높을 때 조회 0.58배(collab 보정). 조회 상위 5개 스킵 26~36%. 방향(원인·결과)은 가를 수 없다.",
         "다음 실험은 첫 3초 후크 하나만 바꿔 비교한다."),
        ("3초 스킵은 '누구에게 보여졌나'와 함께 나타났다", "중간(관찰, 쌍은 3개)",
         "같은 첫 3초인데 쌍 안 시청자 연령 차이 3.1/9.8/20.5%p ↔ 스킵 차이 2.5/15.0/23.1%p. 39개 전체: 팔로워와 연령 거리-스킵 ρ=+0.39(p=.014).",
         "실험 판정 때 시청자 구성도 기록하고, 층이 다르면 비교를 보류한다."),
        ("많이 퍼지는 영상과 팔로우를 부르는 영상은 달랐다", "낮음~중간(관찰)",
         "스킵률-팔로우율 ρ=+0.04. 팔로우율 상위 7개는 정보형 71%·공감유머 0%. 시청자 중 18-24세(내 팔로워의 52%) 비율이 10%p 높을 때 팔로우율 2.0배(길이·시기 보정, p=.035). 길이-팔로우 연관은 유형·시기 보정 시 사라짐(0.91배). 조회 상위와 팔로우 상위가 겹치는 영상은 2개뿐.",
         "팔로워 늘리기는 조회 늘리기와 따로 실험한다(정보형 시리즈·바이오)."),
    ]
    for i, (t, lv, ev, act) in enumerate(concl, 1):
        st.markdown(f"**{i}. {t}** {badge(lv)}", unsafe_allow_html=True)
        st.markdown(f"- 근거: {ev}\n- 의사결정: **{act}**")
    st.success("**한 문장 결론** — 이 계정에서 길이를 줄이는 것이 성과를 높인다는 근거는 실험에서도 과거 자료에서도 확인되지 않았다. "
               "조회와 가장 강하게 함께 움직인 것은 첫 3초 스킵률이었고, 팔로우는 정보형 영상과 내 팔로워와 비슷한 층(18-24세)에 보여진 영상에서 많이 나타났다. "
               "→ 다음 의사결정은 길이가 아니라 **① 첫 3초 훅 실험 ② 도달용·저장용·팔로우용 콘텐츠 배분**이다.")
    st.subheader("가설은 어떻게 판정됐나 — 사전등록과 탐색을 구분")
    hyp = pd.DataFrame([
        ["H1 (사전등록 12/4)", "45초가 15초보다 도달 1,000회당 저장 1.5배 이상", "실험 3쌍", "판단 보류", "저장 4개뿐. 기준을 결과 뒤에 바꾸지 않음"],
        ["H2 (사전등록)", "업로드 전 도달 예측 80% 구간 적중", "실험 6개", "빗나감 0/6", "일반 릴스 교차검증 74% → 모형이 아니라 체험판이 다름"],
        ["탐색 ①", "3초 스킵률이 낮은 영상에서 조회가 많다", "릴스 39개", "함께 나타남 ρ=−0.80", "관찰. 방향 불명"],
        ["탐색 ②", "긴 영상에서 저장·팔로우가 많다", "릴스 38개", "함께 나타남(저장 ρ=.36, 팔로우 ρ=.63, BH 보정 후)", "유형(정보형) 보정 시 사라짐"],
        ["탐색 ③", "스킵률은 보여진 시청자 층과 함께 움직인다", "쌍 3개 + 39개", "함께 나타남 ρ=+0.39", "관찰"],
        ["2차 실험 가설", "첫 3초 훅을 바꾸면 3초 스킵률이 5%p 이상 낮아진다", "주제 쌍 6개 이상", "검증 예정", "⑥탭 설계기·판정기"],
    ], columns=["가설", "내용", "자료", "결과", "비고"])
    st.dataframe(hyp, hide_index=True, width="stretch")
    st.caption("탐색 결과는 결과를 본 뒤 찾은 것이라 '지지됨'이라고 쓰지 않는다(사후 가설 방지). 2차 실험의 사전등록 후보로만 쓴다.")
    st.info("이 결론의 범위: 이 계정(@ihavebhin, 팔로워 약 238명), 2026년 3~12월 릴스. 다른 계정에 일반화하지 않는다.")


# ───────────────────────── ② 시기별 흐름·예측 ─────────────────────────
with tabs[1]:
    st.markdown("게시 순서대로 내 릴스의 조회·팔로우가 어떻게 움직였는지 보고, **과거 패턴으로 다음 영상·다음 달을 예측한 뒤 그 예측 방법이 과거에 얼마나 맞았는지**를 함께 보여 준다.")
    inc_tri = st.checkbox("체험판(12월 실험) 포함", value=False, help="체험판은 비팔로워에게만 배포돼 일반 릴스와 분포가 다르다. 예측에는 기본으로 뺀다.")
    tl = (reels if inc_tri else nor).sort_values("게시일").reset_index(drop=True)
    win = st.slider("최근 몇 개 영상으로 흐름·예측을 계산할까", 5, 15, 8)

    # 1) 조회 흐름 + 이동 중앙값·변동 범위
    tl["로그조회"] = np.log10(tl["Views"])
    tl["이동중앙값"] = 10 ** tl["로그조회"].rolling(win, min_periods=3).median()
    tl["하위25"] = 10 ** tl["로그조회"].rolling(win, min_periods=3).quantile(.25)
    tl["상위25"] = 10 ** tl["로그조회"].rolling(win, min_periods=3).quantile(.75)
    f1 = go.Figure()
    f1.add_trace(go.Scatter(x=tl["게시일"], y=tl["상위25"], line=dict(width=0), showlegend=False, hoverinfo="skip"))
    f1.add_trace(go.Scatter(x=tl["게시일"], y=tl["하위25"], fill="tonexty", fillcolor="rgba(42,111,219,.12)", line=dict(width=0), name=f"최근 {win}개 가운데 50% 범위"))
    f1.add_trace(go.Scatter(x=tl["게시일"], y=tl["이동중앙값"], line=dict(color=BLUE, width=3), name=f"최근 {win}개 중앙값"))
    for g_, c_ in (("일반 릴스", GRAY), ("체험판(실험)", ORANGE)):
        d_ = tl[tl["구분"] == g_]
        f1.add_trace(go.Scatter(x=d_["게시일"], y=d_["Views"], mode="markers", name=g_, marker=dict(color=c_, size=9),
                                text=d_["제목"], hovertemplate="%{text}<br>%{x|%Y-%m-%d}<br>조회 %{y:,}<extra></extra>"))
    f1.update_layout(yaxis_type="log", height=380, title="게시일별 조회(로그)와 흐름", yaxis_title="조회", legend=dict(orientation="h"))
    st.plotly_chart(f1, width="stretch")
    m_ = tl.assign(월=tl["게시일"].dt.to_period("M").astype(str)).groupby("월").agg(
        영상=("ID", "size"), 조회_중앙값=("Views", "median"), 조회_최대=("Views", "max"),
        변동_배수=("로그조회", lambda x: 10 ** (x.quantile(.75) - x.quantile(.25)) if len(x) > 1 else np.nan),
        팔로우=("Follows", "sum"), 만회이상=("Views", lambda x: int((x >= 10000).sum())))
    st.dataframe(m_.round(1).rename(columns={"변동_배수": "변동(상위25÷하위25, 배)", "만회이상": "조회 1만 이상"}), width="stretch")
    st.caption("변동 배수가 클수록 같은 달 안에서 영상마다 성과 차이가 컸다는 뜻. 조회는 게시 후 누적이라 최근 영상(특히 12월)은 아직 덜 쌓였다.")

    # 2) 팔로워는 어디서 늘었나
    st.markdown("#### 팔로워는 어디서 늘었나")
    ff = tl.dropna(subset=["Follows"]).copy()
    ff["누적 팔로우"] = ff["Follows"].cumsum()
    f2 = go.Figure()
    f2.add_trace(go.Bar(x=ff["게시일"], y=ff["Follows"], name="영상별 팔로우", marker_color=GREEN, text=ff["제목"].str[:10],
                        hovertemplate="%{text}<br>%{x|%Y-%m-%d}<br>팔로우 %{y}<extra></extra>"))
    f2.add_trace(go.Scatter(x=ff["게시일"], y=ff["누적 팔로우"], name="누적", yaxis="y2", line=dict(color=BLUE, width=2)))
    f2.update_layout(height=340, yaxis=dict(title="영상별 팔로우"), yaxis2=dict(title="누적", overlaying="y", side="right"), legend=dict(orientation="h"))
    st.plotly_chart(f2, width="stretch")
    top = ff.nlargest(5, "Follows")
    share = top["Follows"].sum() / ff["Follows"].sum() * 100
    st.markdown(f"영상에서 생긴 팔로우 {ff['Follows'].sum():.0f}명 중 **상위 5개 영상이 {share:.0f}%**: " +
                " · ".join(f"{r['제목'][:12]}({r['Follows']:.0f})" for _, r in top.iterrows()) +
                f". 게시월 기준 3~7월 영상에서 {ff.loc[ff['게시일'] < '2026-08-01', 'Follows'].sum() / ff['Follows'].sum() * 100:.0f}%가 나왔다(그 시기 영상이 더 오래 쌓인 점 감안). collab 2개는 팔로우 표시가 없어 빠짐.")
    f3 = px.line(fday, x="날짜", y="팔로워", markers=True, height=260, title="최근 30일 계정 팔로워 수")
    f3.add_vrect(x0="2026-12-04", x1="2026-12-10", fillcolor=ORANGE, opacity=.15, annotation_text="실험(체험판만)")
    for _, r in reels[reels["게시일"] >= "2026-11-17"].iterrows():
        f3.add_vline(x=r["게시일"], line_dash="dot", line_color=ORANGE if r["체험판"] else GREEN)
    st.plotly_chart(f3, width="stretch")
    st.caption("세로 점선 = 그날 게시한 릴스(초록 일반, 주황 체험판). 하루 ±2명은 흔들림. 일반 릴스 2개(12/11·12/13) 뒤 12/12~15에 +6명이 함께 나타났다(관찰).")

    # 3) 예측 + 과거 검증(롤링 백테스트)
    st.markdown("#### 다음 영상 예측과 그 예측법의 과거 성적")
    st.markdown(f"예측법(단순·투명): **직전 {win}개 일반 릴스의 조회 분포**에서 다음 영상의 중앙값과 80% 구간(10~90%)을 잡는다. "
                "이 방법을 과거 각 시점에 그대로 적용해, 실제 다음 영상이 구간 안에 들어왔는지 확인한다(미래 정보 사용 없음).")
    base = nor.sort_values("게시일").reset_index(drop=True)
    lv = np.log10(base["Views"].to_numpy())
    rows_ = []
    for i in range(win, len(base)):
        past_ = lv[i - win:i]
        lo_, md_, hi_ = np.quantile(past_, [.1, .5, .9])
        rows_.append({"게시일": base.loc[i, "게시일"], "제목": base.loc[i, "제목"], "실제": base.loc[i, "Views"],
                      "예측 중앙값": 10 ** md_, "하한": 10 ** lo_, "상한": 10 ** hi_})
    bt = pd.DataFrame(rows_)
    bt["구간 안"] = bt["실제"].between(bt["하한"], bt["상한"])
    bt["오차(배)"] = np.maximum(bt["실제"] / bt["예측 중앙값"], bt["예측 중앙값"] / bt["실제"])
    f4 = go.Figure()
    f4.add_trace(go.Scatter(x=bt["게시일"], y=bt["상한"], line=dict(width=0), showlegend=False, hoverinfo="skip"))
    f4.add_trace(go.Scatter(x=bt["게시일"], y=bt["하한"], fill="tonexty", fillcolor="rgba(46,158,91,.15)", line=dict(width=0), name="예측 80% 구간"))
    f4.add_trace(go.Scatter(x=bt["게시일"], y=bt["예측 중앙값"], line=dict(color=GREEN, dash="dash"), name="예측 중앙값"))
    f4.add_trace(go.Scatter(x=bt["게시일"], y=bt["실제"], mode="markers", name="실제",
                            marker=dict(color=np.where(bt["구간 안"], BLUE, RED), size=9), text=bt["제목"]))
    f4.update_layout(yaxis_type="log", height=360, title="과거 시점마다 '그때까지 데이터로' 예측했다면", legend=dict(orientation="h"))
    st.plotly_chart(f4, width="stretch")
    cov = bt["구간 안"].mean() * 100
    k1, k2, k3 = st.columns(3)
    k1.metric("80% 구간 적중률(과거 검증)", f"{cov:.0f}%", f"{bt['구간 안'].sum()}/{len(bt)}개, 목표 80%", delta_color="off")
    k2.metric("예측 중앙값 오차(중앙값)", f"{bt['오차(배)'].median():.1f}배")
    k3.metric("구간 밖(빨간 점)", f"{(~bt['구간 안']).sum()}개", "대부분 위로 터진 영상" if (bt.loc[~bt['구간 안'], '실제'] > bt.loc[~bt['구간 안'], '상한']).mean() > .5 else "", delta_color="off")

    last = lv[-win:]
    lo_, md_, hi_ = 10 ** np.quantile(last, [.1, .5, .9])
    st.markdown(f"**다음 일반 릴스 1개 예측** (직전 {win}개 기준): 중앙값 **{md_:,.0f}회**, 80% 구간 **{lo_:,.0f} ~ {hi_:,.0f}회**")
    st.caption("예측 근거는 '최근 내 영상들의 성과 분포'뿐이다. 주제·훅을 반영하지 않으므로 ⑥탭 '유사 사례 범위'와 함께 본다. 조회는 누적값이라 실제 비교는 게시 후 같은 기간(예: 30일)으로 한다.")

    st.markdown("#### 다음 한 달 팔로워 시뮬레이션")
    c1, c2 = st.columns(2)
    n_post = c1.slider("한 달 동안 올릴 일반 릴스 수", 1, 20, 6)
    src = c2.radio("팔로우 분포 기준", [f"최근 {win}개", "전체 일반 릴스"], horizontal=True)
    fsrc = base.dropna(subset=["Follows"])
    fsrc = fsrc.tail(win) if src.startswith("최근") else fsrc
    rng2 = np.random.default_rng(20261218)
    sims = rng2.choice(fsrc["Follows"].to_numpy(), size=(5000, n_post), replace=True).sum(axis=1)
    q10, q50, q90 = np.quantile(sims, [.1, .5, .9])
    k = st.columns(3)
    k[0].metric("현재 팔로워", f"{int(fday['팔로워'].iloc[-1])}명")
    k[1].metric("한 달 뒤 예상(중앙값)", f"{int(fday['팔로워'].iloc[-1] + q50)}명", f"+{q50:.0f}", delta_color="off")
    k[2].metric("80% 범위", f"{int(fday['팔로워'].iloc[-1] + q10)} ~ {int(fday['팔로워'].iloc[-1] + q90)}명")
    fh = px.histogram(pd.DataFrame({"한 달 팔로우 증가": sims}), x="한 달 팔로우 증가", nbins=40, height=260)
    st.plotly_chart(fh, width="stretch")
    st.caption(f"방법: 과거 영상별 팔로우 수({len(fsrc)}개)에서 무작위로 {n_post}개를 뽑아 더하기를 5,000번 반복(부트스트랩, seed 20261218). "
               "언팔로우는 반영하지 않아 위쪽으로 치우칠 수 있다. 영상별 팔로우는 누적값이고, 최근 30일 실제 순증은 +6명이었다(체험판 위주 기간). "
               "한 달 뒤 실제 팔로워 수를 이 범위와 비교해 기록한다.")

# ───────────────────────── ② 내 실험 ─────────────────────────
with tabs[2]:
    st.markdown("**설계**: 같은 소재를 45초(L)·15초(S)로 만들어 체험판(비팔로워에게만 노출)으로 하루 간격 게시, 12/4~12/9 22:00. "
                "사전등록 주지표 = 도달 1,000회당 저장, 기준 1.5배. **한계: 3개 주제 모두 45초를 먼저 올림(순서와 길이가 겹침).**")
    e = exp.copy()
    e["주제"] = e["영상ID"].str[:2].map(TOPIC)
    e["버전"] = np.where(e["영상ID"].str.endswith("L"), "45초판", "15초판")
    e["저장/1000도달"] = (e["저장"] / e["도달"] * 1000).round(2)
    e["총시청/1000도달(분)"] = (e["평균 조회 시간(초)"] * e["조회"] / e["도달"] * 1000 / 60).round(1)
    show = e[["영상ID", "주제", "버전", "영상 길이(초)", "도달", "조회", "저장", "저장/1000도달", "평균 조회 시간(초)", "건너뛰기 비율(%)", "총시청/1000도달(분)", "팔로우"]]
    st.dataframe(show, hide_index=True, width="stretch")
    st.caption("출처: data/실험_수집양식.xlsx '실험기록'(2026-12-10 17:00 일괄 기록).")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"#### 사전등록 판정: 판단 보류 {badge('높음(판정 불가라는 사실)')}", unsafe_allow_html=True)
        st.markdown("- 저장: 45초판 3개 / 도달 2,431 vs 15초판 1개 / 도달 2,508 → 합산 정확검정 p=0.30\n"
                    "- 1.5배 차이를 80% 확률로 잡으려면 버전당 도달 **약 8만~16만**이 필요했다(이번 약 2,500).\n"
                    "- 결과를 본 뒤 기준을 바꾸지 않았다(p-해킹 방지).")
        st.caption("출처: output/실험결과/결과_요약.txt, output/강건성_점검.txt")
    with c2:
        st.markdown(f"#### 사후 분석: 시청 지표 {badge('낮음')}", unsafe_allow_html=True)
        st.markdown("- 도달당 총 시청: 45초판이 3쌍 모두 높음(기하평균 1.77배) — 3쌍이라 p=0.125\n"
                    "- 하지만 첫 3초(같은 장면)부터 차이가 났다 → 아래 그래프")
        st.caption("출처: output/사후_시청지표.txt")

    st.markdown("#### 3쌍 한눈에 — 15초판 → 45초판 (선 하나 = 주제 하나)")
    e["3초 통과율(%)"] = 100 - e["건너뛰기 비율(%)"]
    sc = st.columns(3)
    for col_, (met, lab) in zip(sc, [("3초 통과율(%)", "3초 통과율(%)"), ("평균 조회 시간(초)", "평균 시청(초)"), ("저장/1000도달", "도달 1,000회당 저장")]):
        f = go.Figure()
        for ep, colr in zip(["E1", "E2", "E3"], [BLUE, GREEN, ORANGE]):
            s_ = e[e["영상ID"] == ep + "S"][met].iloc[0]; l_ = e[e["영상ID"] == ep + "L"][met].iloc[0]
            f.add_trace(go.Scatter(x=["15초판", "45초판"], y=[s_, l_], mode="lines+markers+text", name=TOPIC[ep],
                                   line=dict(color=colr, width=3), text=[f"{s_:g}", f"{l_:g}"], textposition="top center"))
        f.update_layout(title=lab, height=300, margin=dict(l=10, r=10, t=40, b=10), showlegend=(met == "3초 통과율(%)"), legend=dict(orientation="h"))
        col_.plotly_chart(f, width="stretch")
    st.caption("3쌍 모두 45초판이 같거나 높았지만 ① 3쌍이라 부호 검정 최소 p=0.125 ② 45초판을 항상 하루 먼저 올림 ③ 첫 3초는 같은 장면이라 3초 통과 차이는 길이 효과일 수 없다 → 방향 확인용. 수치: 12/10 기록(사전등록 기준).")
    st.markdown("#### 시청 유지 곡선 — 같은 시점(초)에서 남은 시청자")
    fig = go.Figure()
    cols = st.columns(3)
    for col, ep in zip(cols, ["E1", "E2", "E3"]):
        f = go.Figure()
        for suf, colr, lab in (("L", BLUE, "45초판"), ("S", ORANGE, "15초판")):
            d = curve[curve["영상ID"] == ep + suf]
            f.add_trace(go.Scatter(x=d["초"], y=d["남은시청자_%"], name=lab, line=dict(color=colr, width=3)))
        f.add_vline(x=3, line_dash="dot", line_color=GRAY)
        f.update_layout(title=TOPIC[ep], height=300, margin=dict(l=10, r=10, t=40, b=10),
                        xaxis_title="초", yaxis_title="남은 시청자(%)", yaxis_range=[0, 100], legend=dict(orientation="h"))
        col.plotly_chart(f, width="stretch")
    st.caption("출처: 인스타 '시청한 시간' 캡처 6장(data/raw/유지율그래프) → analysis/유지율_곡선.py. 3초 값이 인사이트 '건너뛰기 비율'과 ±3%p 안에서 일치.")

    st.markdown("#### 왜 첫 3초부터 달랐나 — 시청자 층이 달랐다")
    ages = ["13-17", "18-24", "25-34", "35-44", "45+"]
    rows = []
    for ep in ["E1", "E2", "E3"]:
        a = tri[tri["ID"] == ep + "L"].iloc[0]; b = tri[tri["ID"] == ep + "S"].iloc[0]
        tv = sum(abs(a[f"시청자 {x} %"] - b[f"시청자 {x} %"]) for x in ages) / 2
        rows.append({"주제": TOPIC[ep], "쌍 안 시청자 연령 차이(%p)": round(tv, 1),
                     "3초 스킵 차이(15초−45초, %p)": round(b["스킵"] - a["스킵"], 1),
                     "45초판 여성%": a["시청자 여성 %"], "15초판 여성%": b["시청자 여성 %"],
                     "45초판 18-24%": a["시청자 18-24 %"], "15초판 18-24%": b["시청자 18-24 %"]})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.markdown("시청자 연령 구성이 많이 다른 쌍일수록 스킵 차이가 컸다(3쌍 순위 일치). 주제가 바뀌면 층도 크게 바뀌었다 — "
                "옥토버페스트는 **남성 85~92%**, 파리는 **여성 82~88%** (내 팔로워 여성 84%). 길이보다 '누구에게 배포됐나'와 함께 움직였다.")
    st.caption("출처: 인스타그램 에이전트가 읽은 개별 릴스 인사이트(2026-12-18 15:49 KST), data/raw/인스타에이전트_20261218/")

    st.markdown("#### 체험판 → 본게시 승격 기준 (2차 실험용 가설, 미검증)")
    tri2 = tri.assign(통과=100 - tri["스킵"])
    cut_pass = float((100 - nor["스킵"]).quantile(.25))
    cA, cB = st.columns(2)
    th_p = cA.number_input("3초 통과율 기준(%)", 0.0, 100.0, round(cut_pass, 1), help="기본값 = 일반 릴스 하위 25%")
    th_r = cB.number_input("조회 1,000회당 반응 기준", 0.0, 100.0, 8.0, help="체험판은 비팔로워만 봐서 일반 릴스(중앙값 26)보다 낮게 잡음")
    tri2["승격 후보"] = (tri2["통과"] >= th_p) & (tri2["반응1000"] >= th_r)
    st.dataframe(tri2[["ID", "제목", "통과", "반응1000", "승격 후보"]].round(1).rename(columns={"통과": "3초 통과율(%)", "반응1000": "1,000회당 반응"}), hide_index=True, width="stretch")
    st.caption("기준은 결과를 본 뒤 정한 것이라 이번 6개로 검증할 수 없다. 2차 실험 전에 고정하고, 승격한 영상이 일반 릴스 중앙값 이상 나오는지로 검증한다.")

    with st.expander("같은 영상, 유튜브 쇼츠에서는?"):
        y = yt[["영상ID", "조회", "평균 시청 시간(초)", "좋아요", "구독자 증가"]].copy()
        y["인스타 조회"] = y["영상ID"].map(dict(zip(exp["영상ID"], exp["조회"])))
        st.dataframe(y, hide_index=True)
        st.markdown("영상별 인스타·유튜브 조회 순위 상관 0.14 → 같은 영상도 플랫폼마다 따로 움직였다(6개라 판단 약함).")

# ───────────────────────── ③ 과거 릴스 ─────────────────────────
with tabs[3]:
    c1, c2, c3 = st.columns(3)
    pick_type = c1.multiselect("유형", list(TYPE_KO.values()), default=list(TYPE_KO.values()))
    pick_kind = c2.multiselect("구분", ["일반 릴스", "체험판(실험)"], default=["일반 릴스", "체험판(실험)"])
    no_collab = c3.checkbox("collab(공동작업) 제외", value=False)
    d = reels[reels["유형"].isin(pick_type) & reels["구분"].isin(pick_kind)]
    if no_collab:
        d = d[~d["collab"]]

    xopt = {"3초 스킵률(%)": "스킵", "영상 길이(초)": "길이", "평균 시청(초)": "평균시청", "게시일": "게시일",
            "팔로워와 연령 거리": "연령거리"}
    yopt = {"조회": "Views", "1,000회당 팔로우": "팔로우1000", "1,000회당 저장": "저장1000", "1,000회당 공유": "공유1000", "3초 스킵률(%)": "스킵"}
    a, b = st.columns(2)
    xl = a.selectbox("가로축", list(xopt), index=0)
    yl = b.selectbox("세로축", list(yopt), index=0)
    f = px.scatter(d, x=xopt[xl], y=yopt[yl], color="유형", symbol="구분", hover_name="제목",
                   hover_data={"ID": True, "Views": ":,", "스킵": True, "길이": True, "Follows": True},
                   log_y=(yopt[yl] == "Views"), height=460,
                   color_discrete_map={"정보형": BLUE, "이야기형": GREEN, "공감·유머형": ORANGE})
    f.update_layout(xaxis_title=xl, yaxis_title=yl)
    st.plotly_chart(f, width="stretch")
    m = d[[xopt[xl], yopt[yl]]].dropna()
    if xopt[xl] != "게시일" and len(m) > 4:
        r, p = stats.spearmanr(m.iloc[:, 0], m.iloc[:, 1])
        st.markdown(f"순위 상관 ρ = **{r:+.2f}** (p={p:.3f}, n={len(m)}) — 관찰 자료라 '함께 나타났다'까지만 말할 수 있다.")

    with st.expander("길이와 '끝까지 본 비율' — 길이 지표의 함정"):
        r2 = reels.dropna(subset=["길이"]).assign(시청비율=lambda x: x["평균시청"] / x["길이"] * 100)
        f3 = px.scatter(r2, x="길이", y="시청비율", color="구분", hover_name="제목", height=330,
                        labels={"길이": "영상 길이(초)", "시청비율": "평균 시청 ÷ 길이(%)"}, color_discrete_map={"일반 릴스": BLUE, "체험판(실험)": ORANGE})
        st.plotly_chart(f3, width="stretch")
        rr, pp = stats.spearmanr(r2["길이"], r2["시청비율"])
        st.markdown(f"ρ={rr:+.2f} (p={pp:.3f}, n={len(r2)}). 긴 영상일수록 비율이 낮은 건 계산상 당연하다(분모가 큼). 반대로 평균 시청 '초'는 긴 영상이 당연히 길다. "
                    "둘 다 길이를 평가하는 공정한 지표가 아니어서, 길이 비교에는 3초 스킵·조회당 반응을 쓴다. 길이 결측 1개(에이전트 표·Meta 내보내기 모두 없음).")
    with st.expander("시청자 적합도 — 릴스 시청자가 내 팔로워와 얼마나 다른가"):
        fw = float(fol.loc[fol["항목"] == "Women", "비율"].iloc[0]); fy = float(fol.loc[fol["항목"] == "18-24", "비율"].iloc[0])
        af = reels.assign(여성차=reels["시청자 여성 %"] - fw, 연령차=reels["시청자 18-24 %"] - fy).sort_values("여성차")
        fa = go.Figure()
        fa.add_trace(go.Bar(y=af["제목"].str[:14], x=af["여성차"], name=f"여성 비율 − 팔로워({fw:.1f}%)", orientation="h", marker_color=BLUE))
        fa.add_trace(go.Bar(y=af["제목"].str[:14], x=af["연령차"], name=f"18-24세 비율 − 팔로워({fy:.1f}%)", orientation="h", marker_color=ORANGE))
        fa.update_layout(barmode="group", height=900, xaxis_title="%p (0 = 내 팔로워와 같음)", legend=dict(orientation="h"))
        st.plotly_chart(fa, width="stretch")
        rr, pp = stats.spearmanr(nor["시청자 18-24 %"], nor["팔로우1000"], nan_policy="omit")
        st.markdown(f"옥토버페스트 2개는 여성 비율이 팔로워보다 70%p 가까이 낮았다. 일반 릴스에서 18-24세 비율과 1,000회당 팔로우 ρ={rr:+.2f}(p={pp:.3f}); "
                    "길이·시기 보정 후 10%p당 2.0배(p=.035). 단 18-24세 비율은 시간이 갈수록 줄어 초기 영상 효과와 섞여 있다(관찰).")
    st.markdown("#### 유형별 요약 (일반 릴스)")
    g = nor.groupby("유형").agg(개수=("ID", "size"), 조회_중앙값=("Views", "median"), 스킵_중앙값=("스킵", "median"),
                              평균시청_중앙값=("평균시청", "median"), 팔로우=("Follows", "sum"), 조회합=("Views", "sum"),
                              저장=("Saves", "sum"))
    g["1,000회당 팔로우"] = (g["팔로우"] / g["조회합"] * 1000).round(2)
    g["1,000회당 저장"] = (g["저장"] / g["조회합"] * 1000).round(2)
    st.dataframe(g.drop(columns=["조회합"]).round(1), width="stretch")
    st.caption("유형: 과거 31개는 analysis/eda.py 분류, 12월 8개는 제목·대본 기준 분류(확인 필요). 팔로우 합은 Follows 표시된 릴스만.")

    st.markdown("#### 전체 목록")
    st.dataframe(d[["ID", "게시일", "제목", "유형", "구분", "collab", "길이", "Views", "스킵", "평균시청", "Follows", "Saves", "Shares",
                    "비팔로워 비율(%)", "시청자 여성 %", "시청자 18-24 %"]].sort_values("게시일", ascending=False),
                 hide_index=True, width="stretch")

    st.markdown("#### 팔로워 추이 (11/17~12/16)")
    f2 = px.line(fday, x="날짜", y="팔로워", markers=True, height=280)
    f2.add_vrect(x0="2026-12-04", x1="2026-12-10", fillcolor=ORANGE, opacity=.15, annotation_text="실험 기간(체험판만 게시)")
    st.plotly_chart(f2, width="stretch")
    st.caption("하루 ±2명은 흔들림 수준. 실험 기간엔 늘지 않았고, 12/12~15에 +6. 출처: 계정 인사이트(에이전트, 2026-12-18 15:47).")

# ───────────────────────── ④ 성공 영상 ─────────────────────────
with tabs[4]:
    st.markdown("성공을 두 가지로 나눴다. **많이 퍼진 영상**(조회 상위 20%)과 **팔로우를 부른 영상**(조회 1,000회당 팔로우 상위 20%). "
                "둘이 같은 영상이 아니라는 것 자체가 첫 번째 발견이다.")
    q_view = nor["Views"].quantile(.8)
    fv = nor.dropna(subset=["팔로우1000"])
    q_fol = fv["팔로우1000"].quantile(.8)
    nor["퍼짐"] = nor["Views"] >= q_view
    nor["팔로우형"] = nor["팔로우1000"] >= q_fol
    both = nor[nor["퍼짐"] & nor["팔로우형"]]
    st.markdown(f"- 많이 퍼진 영상: 조회 {q_view:,.0f} 이상 **{nor['퍼짐'].sum()}개** · 팔로우를 부른 영상: 1,000회당 {q_fol:.2f}명 이상 **{nor['팔로우형'].sum()}개** · 둘 다: **{len(both)}개**")

    feats = {"3초 스킵률(%)": "스킵", "평균 시청(초)": "평균시청", "영상 길이(초)": "길이", "비팔로워 비율(%)": "비팔로워 비율(%)",
             "팔로워와 연령 거리": "연령거리", "시청자 여성 %": "시청자 여성 %", "1,000회당 저장": "저장1000", "1,000회당 공유": "공유1000"}

    def compare(flag, name):
        rows = []
        for lab, col in feats.items():
            a, b = nor.loc[nor[flag], col].dropna(), nor.loc[~nor[flag], col].dropna()
            p = stats.mannwhitneyu(a, b).pvalue if len(a) > 2 and len(b) > 2 else np.nan
            rows.append({"지표": lab, f"{name} 중앙값": round(a.median(), 1), "나머지 중앙값": round(b.median(), 1),
                         "차이": round(a.median() - b.median(), 1), "순위합 p": round(p, 3)})
        t = nor.groupby(flag)["유형"].value_counts(normalize=True).unstack().fillna(0).round(2)
        return pd.DataFrame(rows), t

    c1, c2 = st.columns(2)
    for col, flag, name in ((c1, "퍼짐", "많이 퍼진 영상"), (c2, "팔로우형", "팔로우를 부른 영상")):
        with col:
            st.markdown(f"#### {name}은 나머지와 무엇이 달랐나")
            tb, ty = compare(flag, name)
            st.dataframe(tb, hide_index=True, width="stretch")
            ty.index = ty.index.map({True: name, False: "나머지"})
            st.markdown("유형 비율")
            st.dataframe(ty, width="stretch")
    st.markdown("""
**읽는 법 (관찰 결과, 인과 아님)**
- **많이 퍼진 영상**은 3초 스킵률이 뚜렷하게 낮았다(중앙값 29.5% vs 43.0%, p=.001). 1,000회당 공유도 약 2.7배(11.4 vs 4.2), 비팔로워 비율도 높았다. 유형은 섞여 있었다(공감·유머 43%, 이야기 29%, 정보 29%).
- **팔로우를 부른 영상**은 스킵률 차이가 없었다(45.3% vs 39.7%). 대신 영상이 길고(54초 vs 29초) **정보형이 71%**, 공감·유머형은 0개였다. 길이와 정보형이 함께 움직여 둘을 가를 수 없고, 4단계에서 유형·시기를 보정하면 길이 연관은 사라졌다 → '정보형'과 더 가깝다.
- 둘 다에 든 영상은 2개뿐. **'퍼지는 법'(첫 3초·공유)과 '팔로우 받는 법'(정보 가치)을 따로 실험해야 한다.**
""")

    st.markdown("#### 성공 영상 카드 — 평소(일반 릴스 중앙값)와 비교")
    med = nor[list(feats.values())].median()
    succ = nor[nor["퍼짐"] | nor["팔로우형"]].sort_values("Views", ascending=False)
    notes = reels.set_index("ID")["내 해석(왜 잘됐/안됐나)"].dropna().to_dict()
    hooks = reels.set_index("ID")[["훅 유형", "첫 3초에 무엇이 나오나(한 줄)"]].dropna(how="all").to_dict("index")
    for _, r in succ.iterrows():
        tag = " · ".join([t for t, ok in (("많이 퍼짐", r["퍼짐"]), ("팔로우 부름", r["팔로우형"])) if ok])
        diffs = []
        for lab, col in (("3초 스킵", "스킵"), ("평균 시청", "평균시청"), ("팔로워와 연령 거리", "연령거리"), ("1,000회당 저장", "저장1000"), ("1,000회당 공유", "공유1000")):
            if pd.notna(r[col]) and med[col] > 0:
                ratio = r[col] / med[col]
                if ratio <= 0.8 or ratio >= 1.25:
                    diffs.append(f"{lab} {r[col]:.1f} (평소 {med[col]:.1f})")
        with st.container(border=True):
            st.markdown(f"**{r['제목']}** — {r['유형']}{' · collab' if r['collab'] else ''} · {r['게시일']:%Y-%m-%d} · `{tag}`")
            st.markdown(f"조회 {r['Views']:,.0f} · 스킵 {r['스킵']:.0f}% · 평균 시청 {r['평균시청']:.0f}초 · 길이 {r['길이'] if pd.notna(r['길이']) else '?'}초 · 팔로우 {r['Follows'] if pd.notna(r['Follows']) else '–'}")
            st.markdown("평소와 다른 점(데이터): " + ("; ".join(diffs) if diffs else "뚜렷한 차이 없음"))
            if r["ID"] in hooks:
                h = hooks[r["ID"]]
                st.markdown(f"첫 3초(운영자 분류): **{h.get('훅 유형') if pd.notna(h.get('훅 유형')) else '–'}** — {h.get('첫 3초에 무엇이 나오나(한 줄)') if pd.notna(h.get('첫 3초에 무엇이 나오나(한 줄)')) else ''}")
            st.markdown(f"내 해석(운영자): {notes.get(r['ID'], '_아직 안 적음 — data/콘텐츠_분류표.xlsx에 적으면 여기에 표시_')}")

    st.markdown("#### 주제·훅 유형별 성과 (운영자가 직접 분류)")
    if n_coded < 10:
        st.info(f"분류된 릴스 {n_coded}개. data/콘텐츠_분류표.xlsx에 훅 유형·주제를 채우면(10개 이상) 여기에 비교 그래프가 나온다.")
    else:
        by = st.radio("묶는 기준", ["훅 유형", "주제", "시리즈 여부", "저장·댓글 유도 문구"], horizontal=True)
        met = st.radio("지표", ["조회", "3초 스킵률", "1,000회당 반응", "1,000회당 저장", "1,000회당 팔로우"], horizontal=True)
        mc = {"조회": "Views", "3초 스킵률": "스킵", "1,000회당 반응": "반응1000", "1,000회당 저장": "저장1000", "1,000회당 팔로우": "팔로우1000"}[met]
        dd = reels.dropna(subset=[by])
        fs = px.strip(dd, x=by, y=mc, color="구분", hover_name="제목", log_y=(mc == "Views"), height=380,
                      color_discrete_map={"일반 릴스": BLUE, "체험판(실험)": ORANGE}, labels={mc: met})
        med_ = dd.groupby(by)[mc].median()
        for k_, v_ in med_.items():
            fs.add_trace(go.Scatter(x=[k_], y=[v_], mode="markers", marker=dict(symbol="line-ew-open", size=40, color="black"), showlegend=False, hoverinfo="skip"))
        st.plotly_chart(fs, width="stretch")
        st.dataframe(dd.groupby(by).agg(개수=("ID", "size"), 중앙값=(mc, "median"), 하위25=(mc, lambda x: x.quantile(.25)), 상위25=(mc, lambda x: x.quantile(.75))).round(2), width="stretch")
        st.caption("검은 가로선 = 중앙값. 분류는 운영자(나)가 결과를 알고 한 것이라 사후 분류 편향이 있을 수 있다. 개수가 3개 미만인 묶음은 판단하지 않는다. 관찰 결과.")

    st.markdown("#### 실험 영상(12월)은 과거 성공 영상과 무엇이 달랐나")
    grp = pd.concat([nor[nor["퍼짐"]].assign(그룹="과거 많이 퍼진 영상"), nor[~nor["퍼짐"]].assign(그룹="과거 나머지"),
                     tri.assign(그룹="12월 실험(체험판)")])
    t = grp.groupby("그룹")[["Views", "스킵", "평균시청", "비팔로워 비율(%)", "연령거리", "시청자 여성 %", "저장1000", "팔로우1000"]].median().round(1)
    t.columns = ["조회", "3초 스킵(%)", "평균 시청(초)", "비팔로워(%)", "팔로워와 연령 거리", "시청자 여성(%)", "1,000회당 저장", "1,000회당 팔로우"]
    st.dataframe(t.loc[["과거 많이 퍼진 영상", "과거 나머지", "12월 실험(체험판)"]], width="stretch")
    st.markdown("실험 영상은 과거보다 **3초 스킵이 높고, 시청자 층이 내 팔로워와 더 멀었다.** 내용(행사 후기·정보 3가지)도 과거 성공작(내 독일 경험 이야기)과 달랐다. "
                "체험판·12월·주제가 함께 바뀌어 무엇 때문인지는 가를 수 없다.")

# ───────────────────────── ⑤ 의사결정 도우미 ─────────────────────────
with tabs[5]:
    st.markdown("세 가지 결정을 돕는다: **A. 다음 영상 고르기 → B. 실험 설계 → C. 결과 판정.** 마지막에 실행 계획.")

    st.markdown("### A. 다음 영상 고르기 — 목표를 먼저 정하고, 과거 비슷한 영상의 범위를 본다")
    GOALS = {"도달 (조회)": "Views", "반응 (1,000회당 좋아요·댓글·공유·저장)": "반응1000", "저장 (1,000회당)": "저장1000", "전환 (1,000회당 팔로우)": "팔로우1000"}
    c1, c2, c3, c4 = st.columns(4)
    goal = c1.selectbox("목표", list(GOALS))
    keyc = "훅 유형" if n_coded >= 10 else "유형"
    opts = ["전체"] + sorted(nor[keyc].dropna().unique().tolist())
    t_sel = c2.selectbox(f"{'훅 유형(운영자 분류)' if keyc == '훅 유형' else '콘텐츠 유형'}", opts)
    l_sel = c3.slider("예정 길이(초)", 5, 90, (5, 90))
    collab_sel = c4.selectbox("collab", ["상관없음", "collab 아님", "collab"])
    col = GOALS[goal]
    sim = nor[nor["길이"].between(*l_sel) | nor["길이"].isna()]
    if t_sel != "전체":
        sim = sim[sim[keyc] == t_sel]
    if collab_sel != "상관없음":
        sim = sim[sim["collab"] == (collab_sel == "collab")]
    sim = sim.dropna(subset=[col])
    if len(sim) == 0:
        st.warning("조건에 맞는 과거 영상이 없다. 조건을 넓혀 보자.")
    else:
        q1, q2, q3 = sim[col].quantile([.25, .5, .75])
        fmt = (lambda v: f"{v:,.0f}") if col == "Views" else (lambda v: f"{v:.2f}")
        k = st.columns(4)
        k[0].metric("비슷한 과거 영상", f"{len(sim)}개", "5개 미만이면 참고만" if len(sim) < 5 else None, delta_color="off")
        k[1].metric("중앙값", fmt(q2), f"전체 일반 릴스 {fmt(nor[col].median())}", delta_color="off")
        k[2].metric("가운데 50% 범위", f"{fmt(q1)} ~ {fmt(q3)}")
        target = k[3].number_input("내 성공 기준", value=float(round(nor[col].median(), 2)), help="이 값 이상이면 성공으로 본다(게시 전에 정해 두기)")
        st.markdown(f"→ 비슷한 과거 영상 중 성공 기준 이상: **{(sim[col] >= target).mean()*100:.0f}%** ({(sim[col] >= target).sum()}/{len(sim)}개)")
        st.dataframe(sim[["제목", "유형", keyc, "길이", "Views", "스킵", "반응1000", "저장1000", "팔로우1000"]].drop_duplicates().round(2).sort_values(col, ascending=False).T.drop_duplicates().T,
                     hide_index=True, width="stretch")
        st.caption("예측 모형이 아니라 '유사 사례 범위'다. 1차 실험 전 예측 모형은 체험판에서 0/6 적중했다. 게시 전에 성공 기준을 적어 두면 나중에 판정이 정직해진다.")

    st.markdown("### 콘텐츠 포트폴리오 — 목표별로 무엇이 잘 됐나")
    pf = nor.groupby("유형").agg(개수=("ID", "size"), 조회_중앙값=("Views", "median"), 스킵_중앙값=("스킵", "median"),
                               반응1000=("반응1000", "median"), 저장1000=("저장1000", "median"), 팔로우1000=("팔로우1000", "median")).round(2)
    st.dataframe(pf, width="stretch")
    best = {g: pf[c_].idxmax() if c_ != "스킵_중앙값" else pf[c_].idxmin() for g, c_ in [("도달", "조회_중앙값"), ("저장", "저장1000"), ("팔로우", "팔로우1000")]}
    st.markdown(f"과거 중앙값 기준 — 도달: **{best['도달']}**, 저장: **{best['저장']}**, 팔로우: **{best['팔로우']}**가 가장 높았다(관찰, 묶음당 영상 수가 적다).")
    w1, w2, w3 = st.columns(3)
    mix = {t_: c_.number_input(f"한 달 {t_} 개수", 0, 20, v_) for t_, c_, v_ in zip(["공감·유머형", "이야기형", "정보형"], [w1, w2, w3], [2, 1, 3])}
    tot = sum(mix.values())
    if tot:
        exp_v = sum(mix[t_] * pf.loc[t_, "조회_중앙값"] for t_ in mix if t_ in pf.index)
        exp_f = sum(mix[t_] * pf.loc[t_, "조회_중앙값"] * pf.loc[t_, "팔로우1000"] / 1000 for t_ in mix if t_ in pf.index)
        exp_s = sum(mix[t_] * pf.loc[t_, "조회_중앙값"] * pf.loc[t_, "저장1000"] / 1000 for t_ in mix if t_ in pf.index)
        m_ = st.columns(3)
        m_[0].metric("과거 중앙값으로 단순 합산한 조회", f"{exp_v:,.0f}")
        m_[1].metric("팔로우(대략)", f"{exp_f:.1f}명")
        m_[2].metric("저장(대략)", f"{exp_s:.1f}개")
        st.caption("과거 중앙값을 그대로 더한 '대략의 규모'일 뿐 예측이 아니다. 배분은 운영자가 정하고, 한 달 뒤 실제와 비교해 기록한다(예측 기록 습관).")

    st.markdown("### B. 실험 설계기 — 몇 번 올려야 판정할 수 있나")
    metric = st.radio("주지표", ["3초 스킵률(추천)", "1,000회당 저장(1차 실험 지표)"], horizontal=True)
    c1, c2, c3 = st.columns(3)
    if metric.startswith("3초"):
        p0 = c1.number_input("기준 스킵률(%)", 10.0, 90.0, float(round(tri["스킵"].median(), 1))) / 100
        dlt = c2.number_input("잡아내고 싶은 차이(%p)", 1.0, 30.0, 10.0) / 100
        p1 = max(p0 - dlt, 0.01)
    else:
        p0 = c1.number_input("기준 저장률(1,000회당)", 0.1, 20.0, 0.81) / 1000
        ratio = c2.number_input("잡아내고 싶은 배율", 1.1, 5.0, 1.5)
        p1 = p0 * ratio
    power = c3.select_slider("검정력", [0.7, 0.8, 0.9], value=0.8)
    za, zb = stats.norm.ppf(0.95), stats.norm.ppf(power)
    pb = (p0 + p1) / 2
    n = ((za * np.sqrt(2 * pb * (1 - pb)) + zb * np.sqrt(p0 * (1 - p0) + p1 * (1 - p1))) / abs(p1 - p0)) ** 2
    per_video = tri["Views"].median()
    st.metric("버전당 필요한 조회(한쪽 α=0.05)", f"{n:,.0f}회", f"체험판 1개 조회 중앙값 {per_video:,.0f} → 약 {np.ceil(n/per_video):.0f}개 영상", delta_color="off")
    st.caption("시청자를 독립으로 본 근사. 실제로는 영상마다 배포 층이 달라(③탭) 더 많이 필요하다 → 주제 쌍을 여러 개 두고 쌍 단위로 판정한다.")

    st.markdown("**순서 무작위 배정** (1차 실험의 가장 큰 한계 = 45초를 항상 먼저 올린 것)")
    c1, c2 = st.columns([1, 2])
    n_pairs = c1.number_input("주제 쌍 수", 2, 12, 6)
    seed = c1.number_input("seed(기록용)", 0, 99999999, 20261218)
    rng = np.random.default_rng(int(seed))
    order = pd.DataFrame({"주제": [f"T{i+1}" for i in range(int(n_pairs))],
                          "먼저 올릴 버전": rng.choice(["A(현재 후크)", "B(새 후크)"], int(n_pairs))})
    order["나중 버전"] = np.where(order["먼저 올릴 버전"].str.startswith("A"), "B(새 후크)", "A(현재 후크)")
    c2.dataframe(order, hide_index=True, width="stretch")

    st.markdown("**실험 체크리스트** — 한 번에 한 변수만 바꾸기 · 성공 기준을 게시 전에 적기 · 같은 시점에 기록")
    rec = pd.DataFrame({"주제": order["주제"].repeat(2).values, "버전": ["A", "B"] * int(n_pairs),
                        "24h 조회": None, "24h 스킵(%)": None, "72h 조회": None, "72h 스킵(%)": None, "7d 조회": None, "7d 스킵(%)": None, "시청자 18-24(%)": None})
    st.data_editor(rec, hide_index=True, width="stretch", key="rec")
    st.caption("1차 실험은 모든 영상을 12/10 한 시점에 기록해 영상마다 누적 시간이 19~139시간으로 달랐다. 이 표는 그 문제를 막기 위한 기록 양식이다(화면에서만 입력, 저장은 수집양식 엑셀에).")

    st.markdown("### C. 판정기 — 결과를 넣으면 사전등록 기준으로 판정")
    st.caption("사전등록 기준(2차 실험안): B가 A보다 3초 스킵률이 5%p 이상 낮고, 95% 구간이 0을 넘지 않으면 'B 채택'.")
    c1, c2 = st.columns(2)
    va = c1.number_input("A 조회", 1, 10**7, 1200); sa = c1.number_input("A 3초 스킵률(%)", 0.0, 100.0, 65.0); ya = c1.number_input("A 시청자 18-24세(%)", 0.0, 100.0, 45.0)
    vb = c2.number_input("B 조회", 1, 10**7, 1200); sb = c2.number_input("B 3초 스킵률(%)", 0.0, 100.0, 55.0); yb = c2.number_input("B 시청자 18-24세(%)", 0.0, 100.0, 45.0)
    pa, pb2 = sa / 100, sb / 100
    diff = pa - pb2
    se = np.sqrt(pa * (1 - pa) / va + pb2 * (1 - pb2) / vb)
    lo, hi = diff - 1.96 * se, diff + 1.96 * se
    st.markdown(f"스킵 차이(A−B) **{diff*100:+.1f}%p**, 95% 구간 {lo*100:+.1f} ~ {hi*100:+.1f}%p")
    if abs(ya - yb) > 10:
        st.error(f"⚠️ 두 버전의 시청자 18-24세 비율이 {abs(ya-yb):.0f}%p 다르다. 1차 실험에서 층 차이가 스킵 차이와 함께 나타났다 → 이 쌍은 '판정 보류'로 두고 쌍을 더 모은다.")
    elif diff * 100 >= 5 and lo > 0:
        st.success("판정: B(새 후크) 채택 — 사전등록 기준 충족. 이 쌍을 기록하고 다음 쌍에서도 같은 방향인지 확인한다.")
    elif hi < 0:
        st.warning("판정: A 유지 — B가 오히려 스킵이 높다.")
    else:
        st.info("판정: 보류 — 차이가 기준(5%p)에 못 미치거나 구간이 0을 포함한다.")

    st.markdown("### 실행 계획 — 무엇을 · 누가 · 언제 · 어떻게 측정")
    plan = pd.DataFrame([
        ["첫 3초 후크 A/B (같은 본편, 첫 3초만 다르게)", "나(촬영·편집·게시), Claude(배정·판정)", "2027-01, 주제 쌍 6개 이상", "3초 스킵률(주), 평균 시청, 시청자 연령·성별", "B가 5%p 이상 낮고 구간이 0 미포함 + 층 차이 10%p 이하"],
        ["게시 순서 무작위 + 같은 시간(72h) 기록", "나", "모든 쌍", "게시 후 72시간 시점 캡처", "순서 효과를 쌍 사이에서 상쇄"],
        ["팔로우 실험: 같은 정보형 소재에 '다음 편 예고·시리즈 표기' 있음/없음, 또는 바이오 3줄", "나", "후크 실험 뒤 2주", "1,000회당 팔로우, 프로필 방문, 일별 팔로워", "조회와 따로 판정(퍼짐≠팔로우)"],
        ["길이는 제작 편한 쪽으로", "나", "지금부터", "—", "근거 없음(판정 보류)이 근거"],
    ], columns=["무엇을", "누가", "언제", "어떻게 측정", "판정 기준"])
    st.dataframe(plan, hide_index=True, width="stretch")

with tabs[6]:
    st.markdown("### 출처")
    st.dataframe(pd.DataFrame([
        ["실험기록(6개)", "인스타 인사이트 직접 기록", "2026-12-10 17:00", "data/실험_수집양식.xlsx"],
        ["과거 릴스 31개(도달·저장·팔로우)", "Meta 비즈니스 스위트 내보내기", "2026-11-26", "data/raw/부계정_릴스인사이트_meta내보내기_20261126.xlsx"],
        ["릴스 39개 시청 지표·시청자 구성", "인스타그램 에이전트(뮤즈)가 인사이트에서 읽음(2차 자료)", "2026-12-18 15:59", "data/raw/인스타에이전트_20261218/"],
        ["콘텐츠 분류", "뮤즈(AI) 분류 → 운영자 검토", "2026-12-18 16:38", "data/콘텐츠_분류표.xlsx"],
        ["시청 유지 곡선", "휴대폰 캡처 → 픽셀 판독", "2026-12-18", "data/raw/유지율그래프/"],
        ["팔로워 일별·구성", "계정 인사이트(뮤즈)", "2026-12-18 15:47", "data/raw/인스타에이전트_20261218/"],
    ], columns=["자료", "출처", "기준 시각", "파일"]), hide_index=True, width="stretch")
    st.markdown("### 지표 정의")
    st.markdown("- 3초 스킵률 = 인스타 'Reels skip rate'(3초 안에 넘긴 비율), 3초 통과율 = 100 − 스킵률\n"
                "- 조회 1,000회당 X = X ÷ Views × 1,000 (X = 팔로우·저장·공유·반응 합)\n"
                "- 사전등록 주지표(1차 실험) = 도달 1,000회당 저장 (Views가 아니라 **도달** 기준, 12/10 기록)\n"
                "- 팔로워와 연령 거리 = 릴스 시청자 연령 분포와 계정 팔로워 연령 분포의 차이 합 ÷ 2 (%p)")
    st.markdown("### 한계")
    st.markdown("""
- **관찰 자료**: ②④⑤⑥탭의 모든 관계는 '함께 나타났다'이다. 주제·시기·collab·배포 대상이 함께 바뀐다.
- **누적값**: 오래된 영상이 조회·팔로우에 유리하다. 24·48·72시간 시점 값은 인사이트에서 정확히 얻을 수 없었다.
- **실험**: 주제 3쌍, 45초를 항상 먼저 게시(순서와 길이가 겹침), 15초판은 정보량도 적음(풀버전 vs 요약본).
- **체험판**: 비팔로워에게만 배포 → 일반 릴스와 직접 비교에 주의.
- **2차 자료**: 39개 시청 지표·시청자 구성·분류는 다른 AI(뮤즈)가 읽거나 분류한 값. 직접 기록과 대조해 불일치 2건을 확인·해소했고, 분류는 운영자가 검토한다.
- **결측**: 길이 1개(39개 중), collab 2개의 Follows, 개별 릴스 프로필 방문.
- **사후 분류 편향**: 분류는 성과 숫자를 보지 않고 하도록 지시했지만, 운영자 검토 때는 결과를 알고 있다.
- **범위**: 이 계정(팔로워 약 238명)에만 해당한다.
""")

st.divider()
st.caption("재현: README.md 순서대로 analysis/*.py 실행 후 `streamlit run dashboard/app.py`. 원자료 data/raw는 수정하지 않음. "
           "AI 협업·검증 기록: docs/AI협업기록.md. 비교 크리에이터 탭은 공개 데이터 수집이 약관·시간상 어려워 이번 버전에서 뺐다.")
