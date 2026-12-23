"""한국은행 지방이전 의견 모음: opinions.json -> _site/index.html

  python build.py                 페이지를 다시 만든다
  python build.py --add new.json  새 항목을 검사해 넣고 페이지를 다시 만든다
  python build.py --update new.json  이미 실린 사람의 항목을 새 내용으로 바꾼다(링크는 기존 것에 더한다)

항목 꼴(new.json 은 이 항목들의 목록):
  {"stance": "oppose|neutral|support", "group": "politics|official|bok|academia|press|sejong|overseas",
   "date": "2026-12-23", "org": "소속기관·직함",
   "name": "이름(사설이면 '사설')", "overseas": false, "summary": "요지",
   "links": [["매체명", "https://..."]]}

stance 는 요지가 아니라 원문 전체를 읽고 정한다.
  oppose  이전에 반대하거나, 협의 없는 추진·이전의 효과를 비판하는 내용만 있는 것. 끝에 의례적인 절충 문구가 있어도 oppose
  support 이전을 지지하거나, 한은도 예외가 아니라고 하거나, 반대 논거를 반박하는 내용만 있는 것
  neutral 정부와 한은을 함께 비판하거나, 양쪽 근거를 모두 인정하거나, 절충안을 내거나, 찬반을 밝히지 않은 것
group: politics 정치인(선출직·정당), official 관료(정부·청와대), bok 한국은행(전·현직 총재만. 임직원·노조의 의견은 다른 group 으로도 싣지 않는다),
  academia 학계(국내 교수·연구기관, 국내 금융회사 보고서와 대한상공회의소·한국경제인협회 같은 전국 규모 주요 경제단체 입장문도. 시민단체·연대기구의 논평은 싣지 않는다), press 언론(사설·칼럼·기획기사),
  sejong 세종시(세종시장·시청·시의회와 세종 지역 경제·시민단체. 정치인·학계가 아니라 여기로. 세종대는 해당 없음),
  overseas 해외(외국 학자·국제기구·외국 금융회사와 언론). overseas 가 true 이면 group 은 반드시 overseas 로 적는다

화면에는 이름을 앞에, 소속을 뒤에 쓴다. name 이 UNNAMED 에 있으면(사설 등) 매체·기관명이 앞에 온다.
한 사람은 한 항목이다. 이미 실린 사람은 --add 때 건너뛰며, 새로운 말을 했으면 예전 요지까지 합쳐 쓴 항목을 --update 로 넣는다
(date 는 가장 최근 날짜, 요지에는 '12월 17일에는 …, 21일에는 …'처럼 날짜를 적는다). 사설·입장문 등은 같은 기관의 같은 기사나 같은 날 것만 건너뛴다. 언론은 org 가 MAJOR_PRESS 의 매체명으로 시작하는 것만 싣는다(지역지·소규모 매체 제외). 한국은행은 org 가 BOK_ORGS 인 것만 싣는다. 꼴이 틀리면 아무것도 쓰지 않고 멈춘다.
"""
import argparse
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "opinions.json"
PAGE = ROOT / "_site" / "index.html"
TEMPLATE = ROOT / "template.html"
SECTIONS = [
    ("oppose", "지방이전 반대", "본점 이전에 반대하거나, 협의 없는 이전 추진을 비판한 의견이다."),
    ("neutral", "지방이전 중립 및 신중", "찬반을 밝히지 않았거나, 양쪽을 함께 짚으며 숙의와 절충을 주문한 의견이다."),
    ("support", "지방이전 찬성", "본점 이전을 지지하거나, 한은도 예외가 될 수 없다고 보거나, 이전 반대 논거를 반박한 의견이다."),
]
GROUPS = [("politics", "정치인"), ("official", "관료"), ("academia", "학계"), ("press", "언론"),
          ("overseas", "해외"), ("bok", "한국은행"), ("sejong", "세종시")]
KEYS = {"stance", "group", "date", "org", "name", "overseas", "summary", "links"}
# 사람 이름이 아닌 name: 매체·기관명(org)을 앞에 보인다
UNNAMED = {"사설", "칼럼", "기획기사", "보고서", "관계자", "공식 답변", "입장문 · 논평", "경제학자 7명 의견 종합"}
# 언론(group press)은 주요 언론만 싣는다. org 가 이 이름으로 시작하지 않으면 --add 때 건너뛴다
MAJOR_PRESS = (
    "조선일보", "중앙일보", "동아일보", "한국일보", "한겨레", "경향신문", "서울신문", "국민일보", "세계일보", "문화일보",
    "아시아투데이", "매일경제", "한국경제", "서울경제", "헤럴드경제", "머니투데이", "파이낸셜뉴스", "아시아경제",
    "이데일리", "이투데이", "아주경제", "연합뉴스", "연합인포맥스", "뉴시스", "뉴스1",
    "KBS", "MBC", "SBS", "CBS", "YTN", "JTBC", "MBN", "TV조선", "채널A", "코리아헤럴드", "코리아타임스", "코리아중앙데일리",
)
# 한국은행(group bok)은 전·현직 총재만 싣는다. org 가 이와 다르면 --add 때 건너뛴다
BOK_ORGS = ("한국은행 총재", "전 한국은행 총재")
MAX_SUMMARY = 220  # 전문을 옮기지 않고 요지만 싣는다


def check(x):
    if set(x) != KEYS:
        raise ValueError(f"키가 다름: {sorted(set(x) ^ KEYS)}")
    if x["stance"] not in {s[0] for s in SECTIONS}:
        raise ValueError(f"stance: {x['stance']}")
    if x["group"] not in {g[0] for g in GROUPS}:
        raise ValueError(f"group: {x['group']}")
    dt.date.fromisoformat(x["date"])
    if not isinstance(x["overseas"], bool):
        raise ValueError("overseas 는 true/false")
    if x["overseas"] != (x["group"] == "overseas"):
        raise ValueError(f"overseas 와 group 이 맞지 않음: {x['name']}")
    for k in ("org", "name", "summary"):
        if not x[k].strip() or re.search(r"[\[\]{}<>\n]", x[k]):
            raise ValueError(f"{k} 가 비었거나 쓸 수 없는 글자가 있음: {x[k]!r}")
    if len(x["summary"]) > MAX_SUMMARY:
        raise ValueError(f"요지가 {MAX_SUMMARY}자를 넘음: {x['name']}")
    if not x["links"]:
        raise ValueError(f"링크 없음: {x['name']}")
    for label, url in x["links"]:
        if not re.fullmatch(r"https?://[^\s()<>\"]+", url) or re.search(r"[\[\]]", label):
            raise ValueError(f"링크 꼴: {label} {url}")


def norm(url):
    return re.sub(r"^https?://(www\.|m\.)?", "", url).rstrip("/")


def is_dup(x, items):
    urls = {norm(u) for _, u in x["links"]}
    for y in items:
        if y["name"] != x["name"]:
            continue
        if x["name"] not in UNNAMED:
            return True
        if y["org"] != x["org"]:
            continue
        if y["date"] == x["date"] or urls & {norm(u) for _, u in y["links"]}:
            return True
    return False


def update(x, items):
    """같은 사람의 항목을 x 로 바꾼다. 기존 링크는 뒤에 남긴다."""
    old = [i for i, y in enumerate(items) if y["name"] == x["name"]]
    if x["name"] in UNNAMED or len(old) != 1:
        raise ValueError(f"--update 할 항목이 하나가 아님: {x['name']} {len(old)}건")
    y = items[old[0]]
    if x["date"] < y["date"]:
        raise ValueError(f"date 가 기존 항목보다 앞섬: {x['name']}")
    have = {norm(u) for _, u in x["links"]}
    items[old[0]] = {**x, "links": x["links"] + [l for l in y["links"] if norm(l[1]) not in have]}


def ko(d):
    return f"{d.month}월 {d.day}일"


def build(data):
    e = html.escape
    items = data["items"]
    days = [dt.date.fromisoformat(x["date"]) for x in items]
    first, last = min(days), max(days)
    end = ko(last) if last.year == first.year else f"{last.year}년 {ko(last)}"
    nav, out, tabs, ratio = [], [], [], []
    for k, title, intro in SECTIONS:
        mine = [x for x in items if x["stance"] == k]
        tabs.append(f'<a class="{k}" href="#{k}">{title.removeprefix("지방이전 ")} <b>{len(mine)}</b></a>')
        ratio.append(f'<i class="{k}" style="flex: {len(mine)}"></i>')
        nav.append(f'<div class="{k}">\n<a class="stance" href="#{k}">{title} <b>{len(mine)}</b></a>\n<ul>')
        out.append(f'<section id="{k}" class="{k}">\n<h2>{title} <small>{len(mine)}건</small></h2>\n<p class="intro">{intro}</p>')
        for g, gname in GROUPS:
            sub = sorted((x for x in mine if x["group"] == g), key=lambda x: x["date"], reverse=True)
            if not sub:
                nav.append(f'<li><span>{gname} <b>0</b></span></li>')
                continue
            nav.append(f'<li><a href="#{k}-{g}">{gname} <b>{len(sub)}</b></a></li>')
            out.append(f'<div class="group" id="{k}-{g}">\n<h3>{gname} <small>{len(sub)}건</small></h3>\n<div>')
            for x in sub:
                d = dt.date.fromisoformat(x["date"])
                week = "월화수목금토일"[d.weekday()]
                day = (ko(d) if d.year == first.year else f"{d.year}년 {ko(d)}") + f" ({week})"
                links = " ".join(f'<a href="{e(b)}" target="_blank" rel="noopener">{e(a)}</a>' for a, b in x["links"])
                lead, rest = (x["org"], x["name"]) if x["name"] in UNNAMED else (x["name"], x["org"])
                out.append(f'<article>\n<div class="who">\n<h4>{e(lead)} <span class="org">{e(rest)}</span></h4>\n'
                           f'<time datetime="{x["date"]}">{day}</time>\n</div>\n'
                           f'<p>{e(x["summary"])}</p>\n<p class="links"><span class="vh">원문·기사</span> {links}</p>\n</article>')
            out.append("</div>\n</div>")
        nav.append("</ul>\n</div>")
        out.append("</section>")
    page = TEMPLATE.read_text(encoding="utf-8")
    for key, val in {"PERIOD": f"{first.year}년 {ko(first)}부터 {end}까지", "STATUS": re.sub(r"__(.+?)__", r"<u>\1</u>", e(data["status"])),
                     "TOTAL": str(len(items)), "TABS": "\n".join(tabs),
                     "RATIO": f'<div class="ratio" aria-hidden="true">{"".join(ratio)}</div>',
                     "NAV": "\n".join(nav), "BODY": "\n".join(out)}.items():
        page = page.replace("{{" + key + "}}", val)
    PAGE.parent.mkdir(exist_ok=True)
    PAGE.write_text(page, encoding="utf-8", newline="\n")
    print("쪽 생성:", ", ".join(f"{t} {sum(x['stance'] == k for x in items)}" for k, t, _ in SECTIONS))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--add", type=Path)
    ap.add_argument("--update", type=Path)
    ap.add_argument("--status", help="머리 안내의 진행 상황 문장을 바꾼다. __밑줄__ 로 강조한다")
    a = ap.parse_args()
    data = json.loads(DATA.read_text(encoding="utf-8"))
    for x in data["items"]:
        check(x)
    if a.add:
        new = json.loads(a.add.read_text(encoding="utf-8"))
        for x in new:
            check(x)
        added = 0
        for x in new:
            if x["group"] == "press" and not x["org"].startswith(MAJOR_PRESS):
                print("건너뜀(주요 언론 아님):", x["date"], x["org"], x["name"])
                continue
            if x["group"] == "bok" and x["org"] not in BOK_ORGS:
                print("건너뜀(전·현직 총재 아님):", x["date"], x["org"], x["name"])
                continue
            if is_dup(x, data["items"]):
                print("건너뜀(이미 실림):", x["date"], x["org"], x["name"])
                continue
            data["items"].append(x)
            added += 1
            print("추가:", x["stance"], x["date"], x["org"], x["name"])
        print("추가한 항목:", added)
    if a.update:
        for x in json.loads(a.update.read_text(encoding="utf-8")):
            check(x)
            update(x, data["items"])
            print("합침:", x["stance"], x["date"], x["org"], x["name"])
    if a.status:
        if re.search(r"[\[\]{}<>\n]", a.status):
            raise ValueError("status 에 쓸 수 없는 글자가 있음")
        data["status"] = a.status
    if a.add or a.update or a.status:
        DATA.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    build(data)


if __name__ == "__main__":
    main()
