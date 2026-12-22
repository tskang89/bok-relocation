"""한국은행 지방이전 의견 모음: opinions.json -> _site/index.html

  python build.py                 페이지를 다시 만든다
  python build.py --add new.json  새 항목을 검사해 넣고 페이지를 다시 만든다

항목 꼴(new.json 은 이 항목들의 목록):
  {"stance": "oppose|support|neutral", "date": "2026-12-23", "org": "소속기관·직함",
   "name": "이름(사설이면 '사설')", "overseas": false, "summary": "요지",
   "links": [["매체명", "https://..."]]}

같은 사람·매체의 같은 기사, 또는 같은 날의 같은 사람은 건너뛴다. 꼴이 틀리면 아무것도 쓰지 않고 멈춘다.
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
    ("support", "지방이전 찬성", "본점 이전을 지지하거나, 한은도 이전의 예외가 될 수 없다고 본 의견이다."),
]
KEYS = {"stance", "date", "org", "name", "overseas", "summary", "links"}
MAX_SUMMARY = 220  # 전문을 옮기지 않고 요지만 싣는다


def check(x):
    if set(x) != KEYS:
        raise ValueError(f"키가 다름: {sorted(set(x) ^ KEYS)}")
    if x["stance"] not in {s[0] for s in SECTIONS}:
        raise ValueError(f"stance: {x['stance']}")
    dt.date.fromisoformat(x["date"])
    if not isinstance(x["overseas"], bool):
        raise ValueError("overseas 는 true/false")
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
        if x["name"] in ("사설", "칼럼", "보고서", "관계자") and y["org"] != x["org"]:
            continue
        if y["date"] == x["date"] or urls & {norm(u) for _, u in y["links"]}:
            return True
    return False


def ko(d):
    return f"{d.month}월 {d.day}일"


def build(data):
    e = html.escape
    items = data["items"]
    days = [dt.date.fromisoformat(x["date"]) for x in items]
    first, last = min(days), max(days)
    end = ko(last) if last.year == first.year else f"{last.year}년 {ko(last)}"
    groups = {k: [x for x in items if x["stance"] == k] for k, _, _ in SECTIONS}
    nav = "\n".join(f'<a class="{k}" href="#{k}">{t} <b>{len(groups[k])}</b></a>' for k, t, _ in SECTIONS)
    out = []
    for k, title, intro in SECTIONS:
        out.append(f'<section id="{k}" class="{k}">\n<h2>{title} <small>{len(groups[k])}건</small></h2>\n<p class="intro">{intro}</p>')
        for day in sorted({x["date"] for x in groups[k]}, reverse=True):
            d = dt.date.fromisoformat(day)
            head = ko(d) if d.year == first.year else f"{d.year}년 {ko(d)}"
            week = "월화수목금토일"[d.weekday()]
            out.append(f'<h3 id="{k}-{d:%Y%m%d}"><time datetime="{day}">{head} ({week})</time></h3>')
            for x in groups[k]:
                if x["date"] != day:
                    continue
                tag = ' <span class="tag">해외</span>' if x["overseas"] else ""
                links = " ".join(f'<a href="{e(b)}" target="_blank" rel="noopener">{e(a)}</a>' for a, b in x["links"])
                out.append(f'<article>\n<h4><span class="org">{e(x["org"])}</span> {e(x["name"])}{tag}</h4>\n'
                           f'<p>{e(x["summary"])}</p>\n<p class="links"><span>원문·기사</span> {links}</p>\n</article>')
        out.append("</section>")
    page = TEMPLATE.read_text(encoding="utf-8")
    for key, val in {"PERIOD": f"{first.year}년 {ko(first)}부터 {end}까지", "STATUS": e(data["status"]),
                     "NAV": nav, "BODY": "\n".join(out)}.items():
        page = page.replace("{{" + key + "}}", val)
    PAGE.parent.mkdir(exist_ok=True)
    PAGE.write_text(page, encoding="utf-8", newline="\n")
    print("쪽 생성:", ", ".join(f"{t} {len(groups[k])}" for k, t, _ in SECTIONS))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--add", type=Path)
    ap.add_argument("--status", help="머리 안내의 진행 상황 문장을 바꾼다")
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
            if is_dup(x, data["items"]):
                print("건너뜀(중복):", x["date"], x["org"], x["name"])
                continue
            data["items"].append(x)
            added += 1
            print("추가:", x["stance"], x["date"], x["org"], x["name"])
        print("추가한 항목:", added)
    if a.status:
        if re.search(r"[\[\]{}<>\n]", a.status):
            raise ValueError("status 에 쓸 수 없는 글자가 있음")
        data["status"] = a.status
    if a.add or a.status:
        DATA.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    build(data)


if __name__ == "__main__":
    main()
