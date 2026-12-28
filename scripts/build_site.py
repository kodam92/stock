#!/usr/bin/env python3
"""reports/*.md, data/*.json -> 저장소 루트의 index.html, archive.html, pages/*.html 생성 (GitHub Pages, main 브랜치 / (root)). 표준 라이브러리만 사용.

사용: python3 scripts/build_site.py   (저장소 루트에서)
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
DATA = ROOT / "data"
DOCS = ROOT  # Pages가 main 브랜치 루트에서 서비스됨
SITE_TITLE = "국내장 모닝 대시보드"
WEEKDAYS = "월화수목금토일"


# ---------- 작은 마크다운 변환기 (이 저장소 리포트에서 쓰는 문법만) ----------

def inline(text: str) -> str:
    t = html.escape(text, quote=False)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
               lambda m: f'<a href="{html.escape(m.group(2))}" target="_blank" rel="noopener">{m.group(1)}</a>', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = t.replace("강세", '<span class="up">강세</span>').replace("약세", '<span class="down">약세</span>')
    # 등락 색: 한국식(상승 빨강, 하락 파랑)
    t = re.sub(r"(?<![\w.])\+(\d[\d,]*(?:\.\d+)?%?)", r'<span class="up">+\1</span>', t)
    t = re.sub(r"(?<![\w.\-~])-(\d[\d,]*(?:\.\d+)?%)", r'<span class="down">-\1</span>', t)
    return t


def split_row(line: str):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def md_to_html(md: str) -> str:
    md = re.sub(r"<!--.*?-->", "", md, flags=re.S)
    lines = md.split("\n")
    out, i = [], 0
    para = []

    def flush_para():
        if para:
            out.append("<p>" + "<br>".join(inline(p) for p in para) + "</p>")
            para.clear()

    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            flush_para(); i += 1; continue
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m and m.group(2).strip() == "출처":
            flush_para()
            rest = md_to_html("\n".join(lines[i + 1:]))
            out.append(f'<details class="src"><summary>출처</summary>{rest}</details>')
            break
        if m:
            flush_para()
            lvl = len(m.group(1))
            cls = ' class="pick"' if "단타" in m.group(2) else ""
            out.append(f"<h{lvl}{cls}>{inline(m.group(2))}</h{lvl}>")
            i += 1; continue
        if re.match(r"^-{3,}$", s):
            flush_para(); out.append("<hr>"); i += 1; continue
        if s.startswith(">"):
            flush_para()
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip()[1:].strip()); i += 1
            out.append('<blockquote>' + "<br>".join(inline(b) for b in buf if b) + "</blockquote>")
            continue
        if s.startswith("|") and i + 1 < len(lines) and re.match(r"^\|?\s*:?-{2,}", lines[i + 1].strip()):
            flush_para()
            head = split_row(s); i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i])); i += 1
            t = ['<div class="tbl"><table><thead><tr>']
            t += [f"<th>{inline(h)}</th>" for h in head]
            t.append("</tr></thead><tbody>")
            for r in rows:
                t.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
            t.append("</tbody></table></div>")
            out.append("".join(t)); continue
        if re.match(r"^(-|\*|\d+\.)\s+", s):
            flush_para()
            ordered = bool(re.match(r"^\d+\.", s))
            tag = "ol" if ordered else "ul"
            items = []
            while i < len(lines) and re.match(r"^\s*(-|\*|\d+\.)\s+", lines[i]):
                item = re.sub(r"^\s*(-|\*|\d+\.)\s+", "", lines[i])
                cont = []
                while i + 1 < len(lines) and re.match(r"^\s{2,}\S", lines[i + 1]) and not re.match(r"^\s*(-|\*|\d+\.)\s+", lines[i + 1]):
                    cont.append(lines[i + 1].strip()); i += 1
                if cont:
                    items.append("<li>" + inline(item) + "".join(f'<br><span class="li{k}">{inline(c)}</span>' for k, c in enumerate(cont)) + "</li>")
                    i += 1
                    continue
                cb = re.match(r"^\[( |x)\]\s+(.*)$", item)
                if cb:
                    mark = "☑" if cb.group(1) == "x" else "☐"
                    items.append(f'<li class="check">{mark} {inline(cb.group(2))}</li>')
                else:
                    items.append(f"<li>{inline(item)}</li>")
                i += 1
            out.append(f"<{tag}>" + "".join(items) + f"</{tag}>")
            continue
        para.append(s); i += 1
    flush_para()
    return "\n".join(out)


# ---------- 페이지 ----------

CSS = """
:root{--bg:#f6f7f9;--card:#fff;--text:#1d2129;--muted:#6b7280;--line:#e5e7eb;--accent:#2563eb;--up:#d62d2d;--down:#1f5fd6;--th:#f1f3f6}
@media (prefers-color-scheme:dark){:root{--bg:#0f1115;--card:#171a21;--text:#e6e8ec;--muted:#9aa3b2;--line:#2a2f3a;--accent:#7aa2ff;--up:#ff6b6b;--down:#6ea8ff;--th:#1e222b}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.65 -apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",sans-serif}
header{background:var(--card);border-bottom:1px solid var(--line)}
.wrap{max-width:980px;margin:0 auto;padding:0 18px}
header .wrap{display:flex;justify-content:space-between;align-items:center;padding:14px 18px;gap:12px;flex-wrap:wrap}
header a{color:var(--text);text-decoration:none;font-weight:700;font-size:18px}
header nav a{font-weight:500;font-size:14px;color:var(--muted);margin-left:14px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(118px,1fr));gap:10px;margin:18px 0}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.kpi .n{font-size:12px;color:var(--muted)}.kpi .v{font-size:20px;font-weight:700;font-variant-numeric:tabular-nums}.kpi .c{font-size:13px;font-variant-numeric:tabular-nums}
.flows{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px;margin-bottom:18px}
.flow{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.flow h4{margin:0 0 8px;font-size:13px;color:var(--muted);font-weight:600}
.bar{display:grid;grid-template-columns:56px 1fr 90px;align-items:center;gap:8px;font-size:13px;margin:4px 0;font-variant-numeric:tabular-nums}
.bar .track{position:relative;height:10px;background:var(--th);border-radius:5px}
.bar .fill{position:absolute;top:0;height:10px;border-radius:5px}
.bar .mid{position:absolute;left:50%;top:-2px;width:1px;height:14px;background:var(--muted)}
main>article:first-child{margin-top:18px}
article{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:6px 24px 22px;margin-bottom:28px}
article h1{font-size:24px;margin:18px 0 8px}article h2{font-size:19px;margin:28px 0 10px;padding-top:6px;border-top:1px solid var(--line)}
hr+h2{border-top:0;padding-top:0}
article h3{font-size:16px;margin:20px 0 8px}
blockquote{margin:10px 0;padding:10px 14px;background:var(--th);border-left:3px solid var(--accent);border-radius:6px;color:var(--muted);font-size:14px}
.tbl{overflow-x:auto;margin:10px 0}table{border-collapse:collapse;width:100%;font-size:14px}
th,td{border:1px solid var(--line);padding:7px 10px;text-align:left;vertical-align:top}th{background:var(--th);font-weight:600;white-space:nowrap}
td{font-variant-numeric:tabular-nums}
a{color:var(--accent)}hr{border:0;border-top:1px solid var(--line);margin:20px 0}
.up{color:var(--up)}.down{color:var(--down)}li.check{list-style:none;margin-left:-18px}
.archive{list-style:none;padding:0}.archive li{padding:8px 0;border-bottom:1px solid var(--line)}
.watch{background:var(--card);border:1px solid var(--accent);border-radius:12px;padding:12px 14px;margin:18px 0 0}
.watch-top{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.chips{display:flex;gap:6px;flex-wrap:wrap}
.chip{background:var(--th);border:1px solid var(--line);border-radius:999px;padding:2px 10px;font-size:13px}
.watch-form{display:flex;gap:8px;margin:10px 0 6px;flex-wrap:wrap;align-items:center}
.watch-form input{flex:1;min-width:180px;padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--text);font-size:14px}
.watch-form button{padding:8px 14px;border:0;border-radius:8px;background:var(--accent);color:#fff;font-weight:600;cursor:pointer}
.watch-form a{font-size:13px}
h3.sub{font-size:14px;color:var(--muted);margin:0 0 8px}
article ul{padding-left:18px}article li{margin:8px 0}
.li0{color:var(--text)}.li1{color:var(--muted);font-size:14px}.li2,.li3{color:var(--text);font-size:15px}
h2.pick{color:var(--accent)}
details.src{margin-top:24px;font-size:13px;color:var(--muted)}details.src summary{cursor:pointer}
@media (max-width:640px){body{font-size:16px}.wrap{padding:0 12px}header .wrap{padding:12px}
article{padding:2px 14px 16px;border-radius:12px}article h1{font-size:20px}article h2{font-size:18px;margin:22px 0 8px}
.watch{padding:10px 12px}.watch-form input{min-width:0}header a{font-size:16px}header nav a{margin-left:10px}}
footer{color:var(--muted);font-size:12px;text-align:center;padding:10px 0 30px}
.meta{color:var(--muted);font-size:13px;margin-top:14px}
"""


LATEST_DATE = ""  # main()에서 최신 리포트 날짜로 채움

# 휴대폰 브라우저가 예전 페이지를 캐시에서 보여주는 것을 막는 스크립트.
# latest.json(빌드 때마다 새로 씀)을 캐시 없이 읽어, 화면의 최신 날짜가 더 오래됐으면 새 주소로 다시 엽니다.
FRESH_JS = """
(function(){
  var base = document.documentElement.getAttribute('data-base') || '';
  var built = document.documentElement.getAttribute('data-latest') || '';
  var isHome = document.documentElement.getAttribute('data-home') === '1';
  function goLatest(date){ location.href = base + 'index.html?v=' + (date || Date.now()); }
  var links = document.querySelectorAll('a[data-latest-link]');
  for (var i = 0; i < links.length; i++) {
    links[i].addEventListener('click', function(e){ e.preventDefault(); goLatest(Date.now()); });
  }
  function check(){
    fetch(base + 'latest.json?t=' + Date.now(), {cache: 'no-store'})
      .then(function(r){ return r.json(); })
      .then(function(j){
        if (!j || !j.date || j.date === built) return;
        if (isHome && location.search.indexOf('v=' + j.date) === -1) { location.replace(base + 'index.html?v=' + j.date); }
        for (var i = 0; i < links.length; i++) { links[i].href = base + 'index.html?v=' + j.date; }
      }).catch(function(){});
  }
  check();
  window.addEventListener('pageshow', function(e){ if (e.persisted) check(); });
})();
"""


def page(title: str, body: str, base: str = "", home: bool = False) -> str:
    latest_href = f"{base}index.html?v={LATEST_DATE}"
    return f"""<!DOCTYPE html>
<html lang="ko" data-base="{base}" data-latest="{LATEST_DATE}" data-home="{'1' if home else '0'}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
<meta http-equiv="Pragma" content="no-cache">
<meta http-equiv="Expires" content="0">
<title>{html.escape(title)}</title>
<style>{CSS}</style></head>
<body><header><div class="wrap"><a href="{latest_href}" data-latest-link>📈 {SITE_TITLE}</a>
<nav><a href="{latest_href}" data-latest-link>최신</a><a href="{base}archive.html">지난 리포트</a></nav></div></header>
<main class="wrap">{body}</main>
<footer>공개 기사·지표를 정리한 참고 자료이며 투자 권유가 아닙니다. 방향과 전망은 추정입니다.</footer>
<script>{FRESH_JS}</script>
</body></html>
"""


def fmt_num(v, digits=2):
    return f"{v:,.{digits}f}"


def chg_html(pct=None, chg=None):
    if pct is None and chg is None:
        return '<span class="c">&nbsp;</span>'
    val = pct if pct is not None else chg
    cls = "up" if val > 0 else ("down" if val < 0 else "")
    sign = "+" if val > 0 else ""
    parts = []
    if chg is not None:
        parts.append(f"{sign}{fmt_num(chg)}")
    if pct is not None:
        parts.append(f"({sign}{pct:.2f}%)")
    return f'<div class="c {cls}">{" ".join(parts)}</div>'


def kpi_block(d: dict) -> str:
    if not d:
        return ""
    kr, us = d.get("kr", {}), d.get("us", {})
    tiles = []
    for name, key, src in [("코스피", "kospi", kr), ("코스닥", "kosdaq", kr),
                           ("S&P500", "sp500", us), ("나스닥", "nasdaq", us), ("다우", "dow", us)]:
        x = src.get(key)
        if isinstance(x, dict) and "close" in x:
            tiles.append(f'<div class="kpi"><div class="n">{html.escape(name)}</div><div class="v">{fmt_num(x["close"])}</div>'
                         f'{chg_html(x.get("pct"), x.get("chg"))}</div>')
    if kr.get("usdkrw"):
        tiles.append(f'<div class="kpi"><div class="n">원·달러</div><div class="v">{fmt_num(kr["usdkrw"], 1)}</div>{chg_html()}</div>')
    if us.get("us10y_pct"):
        tiles.append(f'<div class="kpi"><div class="n">미 10년물</div><div class="v">{us["us10y_pct"]:.2f}%</div>{chg_html()}</div>')
    out = '<div class="kpis">' + "".join(tiles) + "</div>"
    note = []
    if d.get("kr_session"):
        note.append(f"국내 {d['kr_session']}")
    if d.get("us_session"):
        note.append(f"미국 {d['us_session']}")
    if note:
        out += f'<div class="meta">지표 기준: {" · ".join(note)} 마감</div>'
    return out


def flows_block(d: dict) -> str:
    kr = (d or {}).get("kr", {})
    out = ""
    flows = kr.get("flows_100m_krw", {})
    if flows:
        mx = max((abs(v) for m in flows.values() for v in m.values()), default=1) or 1
        cards = []
        for mkt, label in [("kospi", "코스피 투자자별 순매수 (억 원)"), ("kosdaq", "코스닥 투자자별 순매수 (억 원)")]:
            m = flows.get(mkt)
            if not m:
                continue
            rows = []
            for k, nm in [("individual", "개인"), ("foreign", "외국인"), ("institution", "기관")]:
                v = m.get(k)
                if v is None:
                    continue
                w = abs(v) / mx * 50
                left = 50 if v >= 0 else 50 - w
                color = "var(--up)" if v >= 0 else "var(--down)"
                cls = "up" if v > 0 else "down"
                rows.append(f'<div class="bar"><span>{nm}</span><span class="track"><span class="mid"></span>'
                            f'<span class="fill" style="left:{left:.1f}%;width:{w:.1f}%;background:{color}"></span></span>'
                            f'<span class="{cls}" style="text-align:right">{v:+,}</span></div>')
            cards.append(f'<div class="flow"><h4>{label}</h4>{"".join(rows)}</div>')
        out += '<h3 class="sub">[참고] 전일 투자자별 순매수</h3><div class="flows">' + "".join(cards) + "</div>"
    return out


REPO = "kodam92/stock"


def read_watchlist():
    p = ROOT / "watchlist.txt"
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        out.append(line.split("|")[0].strip())
    return out


def watch_block() -> str:
    names = read_watchlist()
    chips = "".join(f'<span class="chip">{html.escape(n)}</span>' for n in names) or '<span class="meta">아직 없음</span>'
    return f"""<section class="watch">
<div class="watch-top"><strong>요청 분석 종목</strong><span class="chips">{chips}</span></div>
<form class="watch-form" onsubmit="return addStock(event)">
<input id="stockName" maxlength="30" placeholder="종목명 추가" autocomplete="off">
<button type="submit">추가 요청</button>
<a href="https://github.com/{REPO}/edit/main/watchlist.txt" target="_blank" rel="noopener">목록 편집</a>
</form>
<div class="meta">GitHub 화면에서 Submit → 다음 날부터 분석 (kodam92 계정만 반영)</div>
</section>
<script>
function addStock(e){{e.preventDefault();var n=document.getElementById('stockName').value.trim();
if(!n){{return false;}}if(n.length>30){{alert('종목명은 30자 이내로 적어 주세요');return false;}}
var t=encodeURIComponent('[관심종목] '+n);var b=encodeURIComponent('요청 분석 종목 추가: '+n+'\\n\\n(다음 날 아침 갱신 때 watchlist.txt에 반영됩니다)');
window.open('https://github.com/{REPO}/issues/new?title='+t+'&body='+b,'_blank','noopener');return false;}}
</script>"""


def label(date: str) -> str:
    from datetime import date as dt
    y, m, dd = map(int, date.split("-"))
    return f"{date} ({WEEKDAYS[dt(y, m, dd).weekday()]})"


def main():
    files = sorted(REPORTS.glob("*/*.md")) + sorted(REPORTS.glob("*.md"))
    reports = sorted({p.stem: p for p in files if re.match(r"\d{4}-\d{2}-\d{2}$", p.stem)}.items(), reverse=True)
    if not reports:
        raise SystemExit("reports/ 에 리포트가 없습니다")
    (DOCS / "pages").mkdir(parents=True, exist_ok=True)
    (DOCS / ".nojekyll").write_text("")
    global LATEST_DATE
    LATEST_DATE = reports[0][0]
    (DOCS / "latest.json").write_text(json.dumps({"date": LATEST_DATE}) + "\n", encoding="utf-8")

    def data_for(date):
        p = DATA / f"{date}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    for i, (date, path) in enumerate(reports):
        dd = data_for(date)
        body = "<article>" + md_to_html(path.read_text(encoding="utf-8")) + "</article>"
        nav = []
        if i + 1 < len(reports):
            nav.append(f'<a href="{reports[i+1][0]}.html">← {label(reports[i+1][0])}</a>')
        if i > 0:
            nav.append(f'<a href="{reports[i-1][0]}.html">{label(reports[i-1][0])} →</a>')
        body += '<p class="meta">' + " &nbsp;|&nbsp; ".join(nav) + "</p>" if nav else ""
        html_ = page(f"{label(date)} · {SITE_TITLE}", body, base="../")
        (DOCS / "pages" / f"{date}.html").write_text(html_, encoding="utf-8")

    latest_date, latest_path = reports[0]
    ld = data_for(latest_date)
    body = watch_block() + "<article>" + md_to_html(latest_path.read_text(encoding="utf-8")) + "</article>"
    (DOCS / "index.html").write_text(page(SITE_TITLE, body, home=True), encoding="utf-8")

    items = "".join(f'<li><a href="pages/{d}.html">{label(d)}</a></li>' for d, _ in reports)
    (DOCS / "archive.html").write_text(
        page(f"지난 리포트 · {SITE_TITLE}", f"<article><h1>지난 리포트</h1><ul class='archive'>{items}</ul></article>"),
        encoding="utf-8")
    print(f"built {len(reports)} report(s); latest {latest_date}")


if __name__ == "__main__":
    main()
