# -*- coding: utf-8 -*-
"""크레마 '하루 읽을거리' 책 만들기.

입력(있는 것만):
  --brief   모닝 브리프 문서(JSON 한 줄 또는 JSON 파일, data.html)
  --misang  미장 아침노트 문서(JSON, data.idx/movers/...)
  --ledger  레시피 노트 ledger/YYYY-MM 문서 (가게 장, --shop 일 때만 씀)
  --repo    luckyhan-app 경로 (data.json 수급)
출력: --out 파일 (책 JSON)

책 JSON: {"date","made","chapters":[{"id","grp","title","sub","blocks":[...]}]}
블록: {"t":"lead|h|p|note","x":..} / {"t":"li","h":..,"x":..,"n":번호} / {"t":"kv","rows":[[이름,값,부가],...]}
글 안의 **굵게** 는 화면에서 굵게 보인다.
"""
import argparse, binascii, datetime, hashlib, hmac, html, json, os, re
from html.parser import HTMLParser


def load_doc(path):
    """artifact DB 파일(한 줄에 JSON 하나, 앞에 notice) 또는 그냥 JSON."""
    if not path or not os.path.exists(path):
        return None
    txt = open(path, encoding="utf-8").read().strip()
    for line in [txt] + txt.splitlines():
        line = line.strip()
        i = line.find("{")
        if i < 0:
            continue
        try:
            o = json.loads(line[i:])
        except ValueError:
            continue
        return o.get("data", o) if isinstance(o, dict) else None
    return None


def clean(s):
    s = html.unescape(re.sub(r"\s+", " ", s or "")).strip()
    return s


def first_sentences(s, limit=150):
    """긴 설명은 앞 문장 위주로 줄인다(한 장에 들어가게)."""
    s = clean(s)
    if len(s) <= limit:
        return s
    parts = re.split(r"(?<=[.다요])\s+", s)
    out = ""
    for p in parts:
        if out and len(out) + len(p) + 1 > limit:
            break
        out = (out + " " + p).strip()
    if not out:
        out = s[:limit].rstrip() + "…"
    return out


# ---------------- 모닝 브리프(HTML) ----------------
class BriefParser(HTMLParser):
    """section/h2/p/li(a.t + span.s)/act 구조를 블록으로 바꾼다. 링크 주소는 버린다."""

    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.secs = []          # [{"h2","items":[...]}]
        self.top = {"date": "", "h1": "", "acts": []}
        self.cur = None         # 현재 section
        self.stack = []
        self.buf = None         # 모으는 글
        self.kind = None
        self.li = None
        self.act = None
        self.in_svg = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = (a.get("class") or "").split()
        if tag == "svg":
            self.in_svg += 1
        if self.in_svg:
            return
        if tag == "section":
            self.cur = {"h2": "", "items": []}
            self.secs.append(self.cur)
        elif tag == "h1":
            self.buf, self.kind = [], "h1"
        elif tag == "h2":
            self.buf, self.kind = [], "h2"
        elif tag == "p" and self.kind is None:
            self.buf = []
            if "date" in cls:
                self.kind = "date"
            elif "note" in cls:
                self.kind = "note"
            elif self.act is not None:
                self.kind = "actp"
            else:
                self.kind = "p"
        elif tag == "div" and "act" in cls:
            self.act = {"b": "", "p": ""}
        elif tag == "b" and self.act is not None and self.kind is None:
            self.buf, self.kind = [], "actb"
        elif tag == "li":
            self.li = {"h": "", "x": ""}
        elif tag == "a" and self.li is not None and "t" in cls:
            self.buf, self.kind = [], "lih"
        elif tag == "span" and self.li is not None and "s" in cls:
            self.buf, self.kind = [], "lix"
        elif tag in ("b", "strong") and self.buf is not None and self.kind in ("p", "lix", "actp"):
            self.buf.append("**")

    def handle_endtag(self, tag):
        if tag == "svg":
            self.in_svg = max(0, self.in_svg - 1)
            return
        if self.in_svg:
            return
        if tag in ("b", "strong") and self.buf is not None and self.kind in ("p", "lix", "actp"):
            self.buf.append("**")
            return
        k = self.kind
        if k and ((tag == "h1" and k == "h1") or (tag == "h2" and k == "h2") or (tag == "p" and k in ("p", "note", "date", "actp"))
                  or (tag == "b" and k == "actb") or (tag == "a" and k == "lih") or (tag == "span" and k == "lix")):
            t = clean("".join(self.buf)).replace("****", "")
            if k == "h1":
                self.top["h1"] = t
            elif k == "date":
                self.top["date"] = t
            elif k == "h2" and self.cur is not None:
                self.cur["h2"] = t
            elif k == "actb":
                self.act["b"] = t
            elif k == "actp":
                self.act["p"] = t
            elif k == "lih":
                self.li["h"] = t
            elif k == "lix":
                self.li["x"] = t
            elif self.cur is not None:
                self.cur["items"].append({"t": k, "x": t})
            self.buf, self.kind = None, None
            return
        if tag == "li" and self.li is not None:
            if self.cur is not None:
                self.cur["items"].append({"t": "li", "h": self.li["h"], "x": self.li["x"]})
            self.li = None
        elif tag == "div" and self.act is not None and self.kind is None and (self.act["b"] or self.act["p"]):
            self.top["acts"].append(self.act)
            self.act = None

    def handle_data(self, d):
        if self.in_svg:
            return
        if self.buf is not None:
            self.buf.append(d)


def act_label(b):
    """'12 – 5 PM' → '12~17시', '5 PM onward' → '17시 이후'."""
    toks = re.findall(r"(\d+)\s*(AM|PM)?", b)
    if not toks:
        return b
    hrs, suf = [], None
    for h, sfx in reversed(toks):
        suf = sfx or suf
        h = int(h)
        if suf == "PM" and h < 12:
            h += 12
        if suf == "AM" and h == 12:
            h = 0
        hrs.insert(0, h)
    lab = "~".join(str(h) for h in hrs) + "시"
    if "onward" in b or "이후" in b:
        lab += " 이후"
    return lab


def brief_chapters(doc, shop):
    p = BriefParser()
    p.feed(doc.get("html", ""))
    out = []
    date = doc.get("date", "")
    sub = p.top["date"] or date
    if shop:
        # 오늘(날씨·일정) — 개인 일정이 섞일 수 있어 가게 장으로만
        h1 = re.sub(r"[,，]?\s*[^\s,.]{1,12}님(?=[.!?,\s]|$)", "", p.top["h1"]).strip().rstrip(",")
        blocks = []
        if h1:
            blocks.append({"t": "lead", "x": h1})
        for a in p.top["acts"]:
            blocks.append({"t": "li", "h": act_label(a["b"]), "x": a["p"]})
        if blocks:
            out.append({"id": "today", "grp": "shop", "title": "오늘 하루", "sub": sub, "blocks": blocks})
    for s in p.secs:
        h2 = s["h2"]
        if not h2:
            continue  # 제목 없는 칸(챙길 일·메일)은 넣지 않는다
        is_shop = "매출" in h2
        if is_shop and not shop:
            continue
        blocks, n = [], 0
        for it in s["items"]:
            if it["t"] == "li":
                n += 1
                x = it["x"] if is_shop else first_sentences(it["x"], 170)
                blocks.append({"t": "li", "n": n, "h": it["h"], "x": x})
            elif it["t"] == "note":
                blocks.append({"t": "note", "x": it["x"]})
            elif it["x"]:
                blocks.append({"t": "p", "x": it["x"]})
        if blocks:
            out.append({"id": "brief-" + str(len(out)), "grp": "shop" if is_shop else "brief",
                        "title": h2, "sub": "모닝 브리프 · " + sub, "blocks": blocks})
    # 상승·하락 종목은 한 장으로 묶어 짧게
    up = [c for c in out if c["title"].startswith("상승")]
    dn = [c for c in out if c["title"].startswith("하락")]
    if up and dn:
        u, d = up[0], dn[0]
        u["title"] = "상승·하락 상위 종목"
        bl = [{"t": "h", "x": "상승"}] + [dict(b, x=first_sentences(b.get("x", ""), 60)) for b in u["blocks"] if b["t"] == "li"]
        bl += [{"t": "h", "x": "하락"}] + [dict(b, x=first_sentences(b.get("x", ""), 60)) for b in d["blocks"] if b["t"] == "li"]
        u["blocks"] = bl
        out.remove(d)
    return out


# ---------------- 미장 아침노트 ----------------
def pct(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v or "")
    return ("+" if v > 0 else "") + ("%.2f" % v) + "%"


def misang_chapters(m):
    out = []
    us = m.get("us", "")
    sub = "미장 아침노트 · 미국 " + us
    caps = m.get("caps") or {}

    def capname(n):
        c = caps.get(n)
        return n if c is None else "%s(%s조)" % (n, ("%g" % c))

    # 1) 간밤 미국
    bl = []
    rows = [[i.get("n", ""), pct(i.get("c")), ""] for i in m.get("idx", [])]
    if rows:
        bl.append({"t": "kv", "rows": rows})
    if m.get("idxNote"):
        bl.append({"t": "p", "x": m["idxNote"]})
    for x in m.get("macro", []):
        arrow = "▲" if x.get("d") == "up" else ("▼" if x.get("d") == "down" else "")
        bl.append({"t": "li", "h": "%s %s %s" % (x.get("n", ""), x.get("v", ""), arrow), "x": first_sentences(x.get("t", ""), 120)})
    if bl:
        out.append({"id": "misang-us", "grp": "misang", "title": "간밤 미국 증시", "sub": sub, "blocks": bl})
    # 2) 특징주
    bl = []
    for i, mv in enumerate(m.get("movers", [])):
        kr = ", ".join(capname(k.get("n", "")) for k in (mv.get("kr") or [])[:4])
        x = first_sentences(mv.get("t", ""), 110)
        if kr:
            x += " → " + kr
        bl.append({"t": "li", "n": i + 1, "h": "%s %s" % (mv.get("n", ""), mv.get("c", "")), "x": x})
    if bl:
        out.append({"id": "misang-movers", "grp": "misang", "title": "미국 특징주와 국내 연결", "sub": sub + " · 괄호는 시총(조)", "blocks": bl})
    # 3) 이슈
    bl = []
    for i, it in enumerate(m.get("issues", [])):
        t = clean(it.get("t", ""))
        mt = re.match(r"^\[([^\]]+)\]\s*(.*)$", t)
        h, x = (mt.group(1), mt.group(2)) if mt else ("이슈", t)
        secs = " · ".join(it.get("s") or [])
        bl.append({"t": "li", "n": i + 1, "h": h + (" — " + secs if secs else ""), "x": first_sentences(x, 200)})
    if bl:
        out.append({"id": "misang-issues", "grp": "misang", "title": "정책·이슈", "sub": sub, "blocks": bl})
    # 4) 관심 섹터
    bl = []
    for s in m.get("sectors", []):
        names = ", ".join(capname(x.get("n", "")) for x in (s.get("stocks") or [])[:6])
        bl.append({"t": "li", "h": "▶ " + s.get("n", ""), "x": first_sentences(s.get("today", ""), 130) + ("\n" + names if names else "")})
    if bl:
        out.append({"id": "misang-sectors", "grp": "misang", "title": "오늘 관심 섹터", "sub": sub + " · 괄호는 시총(조)", "blocks": bl})
    # 5) 코멘트
    bl = [{"t": "p", "x": clean(c)} for c in m.get("comment", []) if c]
    if bl:
        out.append({"id": "misang-comment", "grp": "misang", "title": "미장 코멘트", "sub": sub, "blocks": bl})
    return out


# ---------------- 수급 (luckyhan-app data.json) ----------------
def eok(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "-"
    return ("+" if v > 0 else "") + ("{:,.0f}".format(v)) + "억"


def flow_chapters(repo):
    path = os.path.join(repo or "", "data.json")
    if not repo or not os.path.exists(path):
        return []
    d = json.load(open(path, encoding="utf-8"))
    stocks, groups = d.get("stocks", {}), d.get("groups", [])
    # v 순서: 연기금, 사모, 투신, 기관, 외국인, 개인 / s 순서: groups
    want = [("pension", "연기금", 0), ("foreign", "외국인", 4)]
    bl = []
    for key, label, vi in want:
        if key not in groups:
            continue
        gi = groups.index(key)
        codes = ((d.get("lists") or {}).get(key) or {}).get("buy") or []
        rows = []
        for c in codes[:7]:
            s = stocks.get(c)
            if not s:
                continue
            st = (s.get("s") or [0] * 4)[gi] if len(s.get("s") or []) > gi else 0
            amt = (s.get("v") or [None] * 6)[vi]
            p = s.get("p") or []
            chg = pct(p[1]) if len(p) > 1 else ""
            rows.append([s.get("n", c), "%d일 연속" % st if st else "-", eok(amt) + (" · " + chg if chg else "")])
        if rows:
            bl.append({"t": "h", "x": label + " 연속 순매수"})
            bl.append({"t": "kv", "rows": rows})
    secs = sorted([x for x in d.get("sectors", []) if x.get("chg") is not None], key=lambda x: -x["chg"])
    if secs:
        bl.append({"t": "h", "x": "업종 등락 (강한 순)"})
        top, bot = secs[:4], secs[-2:]
        bl.append({"t": "p", "x": " · ".join("%s %s" % (x["n"], pct(x["chg"])) for x in top)
                   + "  /  약한 곳: " + " · ".join("%s %s" % (x["n"], pct(x["chg"])) for x in bot)})
    if not bl:
        return []
    upd = d.get("updated", d.get("date", ""))
    return [{"id": "flow", "grp": "flow", "title": "수급: 연속 순매수", "sub": "주식 수급 앱 · %s 기준 · 금액은 그날 순매수" % upd, "blocks": bl}]


# ---------------- 가게: 오늘 굽는 양 (레시피 노트) ----------------
ITEMS = [  # (id, 이름, 묶음)
    ("2z8q95y", "오리지날", "식빵"), ("o6aryyv", "치즈치즈", "식빵"), ("1wuxfi4", "크렌베리호두", "식빵"),
    ("x3jcwfx", "우리밤", "식빵"), ("qvp1r8m", "스윗플레인", "식빵"), ("ehbjpix", "올리브치즈", "식빵"),
    ("mj1cwjw", "바질", "식빵"), ("fopo4u0", "콩고물쑥", "식빵"),
    ("akj90yr", "기본", "소금빵"), ("hwhxqn2", "초코", "소금빵"), ("oin8va6", "치즈", "소금빵"), ("l78h6d6", "바질", "소금빵"),
    ("hdsx0y5", "가나슈 티그레", "제과"), ("g4q7kwx", "흑임자 티그레", "제과"), ("qywdcd3", "녹차 티그레", "제과"),
    ("7udvzej", "두바이티그레", "제과"), ("2v853m3", "휘낭시에 피칸", "제과"), ("fsrc4cf", "휘낭시에 플레인", "제과"),
    ("xbizck5", "휘낭시에 솔티", "제과"), ("w4rjxbm", "까눌레", "제과"), ("22k7ooq", "에그타르트", "제과"), ("rq7ced9", "마들렌", "제과"),
]


def shop_chapters(ledger, date):
    if not ledger:
        return []
    day = (ledger.get("days") or {}).get(date)
    if not day:
        return []
    fc = (day.get("forecast") or {}).get("items") or {}
    items = day.get("items") or {}
    made_any = any((items.get(i) or {}).get("made") for i, _, _ in ITEMS)
    bl, groups = [], {}
    for iid, name, grp in ITEMS:
        made = (items.get(iid) or {}).get("made")
        n = made if made_any and made is not None else fc.get(iid)
        if not n:
            continue
        groups.setdefault(grp, []).append((name, n))
    for grp in ("식빵", "소금빵", "제과"):
        g = groups.get(grp)
        if not g:
            continue
        total = sum(n for _, n in g)
        bl.append({"t": "h", "x": "%s  합계 %d개" % (grp, total)})
        if grp == "제과":
            # 사용자 요청: 티그레 한 줄, 휘낭시에 한 줄, 까눌레·에그타르트(나머지) 한 줄
            lines = []
            for key in ("티그레", "휘낭시에"):
                part = [(nm, n) for nm, n in g if key in nm]
                if part:
                    lines.append(key + " — " + " · ".join("%s **%d**" % (nm.replace(key, "").strip(), n) for nm, n in part))
            rest = [(nm, n) for nm, n in g if "티그레" not in nm and "휘낭시에" not in nm]
            if rest:
                lines.append(" · ".join("%s **%d**" % (nm, n) for nm, n in rest))
            bl.append({"t": "p", "x": "\n".join(lines)})
        else:
            bl.append({"t": "p", "x": " · ".join("%s **%d**" % (nm, n) for nm, n in g)})
    f = day.get("forecast") or {}
    extra = []
    if f.get("gift") is not None:
        extra.append("선물세트 예측 %s개" % f["gift"])
    if f.get("revenue"):
        extra.append("매장 매출 예측 %s만 원" % int(round(f["revenue"] / 10000.0)))
    if extra:
        bl.append({"t": "note", "x": " · ".join(extra)})
    if not bl:
        return []
    src = "앱에 입력한 생산 수량" if made_any else "앱 예측(생산 입력 전)"
    return [{"id": "shop-make", "grp": "shop", "title": "오늘 굽는 양", "sub": "레시피 노트 · " + src, "blocks": bl}]


# ---------------- 가게 장 잠그기 ----------------
# 공개 저장소에 올라가므로 가게 장은 잠근다. 공개키 방식(X25519): 여기(예약 작업)는 공개키(reader/lock_pub.txt)만 알고,
# 크레마는 사용자가 넣은 암호 → PBKDF2 → 비밀키로 푼다. 암호·비밀키는 저장소와 예약 작업 어디에도 없다.
# 섞기는 HMAC-SHA256 카운터 방식, 확인값(tag)은 HMAC-SHA256. 크레마 index.html 의 LK 가 같은 방식으로 푼다.
P25519 = 2 ** 255 - 19
LOCK_SALT = b"luckyhan-reader-x25519"
LOCK_ITER = 6000


def x25519(k, u):
    k = bytearray(k)
    k[0] &= 248
    k[31] &= 127
    k[31] |= 64
    n = int.from_bytes(bytes(k), "little")
    x1 = int.from_bytes(u, "little") & ((1 << 255) - 1)
    x2, z2, x3, z3, swap = 1, 0, x1, 1, 0
    for t in range(254, -1, -1):
        kt = (n >> t) & 1
        swap ^= kt
        if swap:
            x2, x3, z2, z3 = x3, x2, z3, z2
        swap = kt
        A, B = (x2 + z2) % P25519, (x2 - z2) % P25519
        AA, BB = A * A % P25519, B * B % P25519
        E = (AA - BB) % P25519
        C, D = (x3 + z3) % P25519, (x3 - z3) % P25519
        DA, CB = D * A % P25519, C * B % P25519
        x3, z3 = (DA + CB) ** 2 % P25519, x1 * (DA - CB) ** 2 % P25519
        x2, z2 = AA * BB % P25519, E * (AA + 121665 * E) % P25519
    if swap:
        x2, z2 = x3, z3
    return (x2 * pow(z2, P25519 - 2, P25519) % P25519).to_bytes(32, "little")


BASE = (9).to_bytes(32, "little")


def norm_pass(p):
    return re.sub(r"[\s\-]", "", p or "").lower()


def seed_from_pass(p):
    return hashlib.pbkdf2_hmac("sha256", norm_pass(p).encode("utf-8"), LOCK_SALT, LOCK_ITER, 32)


def _stream(shared, nonce, data):
    ek = hmac.new(shared, b"enc", hashlib.sha256).digest()
    ks, i = b"", 0
    while len(ks) < len(data):
        ks += hmac.new(ek, nonce + i.to_bytes(4, "big"), hashlib.sha256).digest()
        i += 1
    return bytes(a ^ b for a, b in zip(data, ks))


def lock(obj, pub_hex):
    pub = binascii.unhexlify(pub_hex)
    eph, nonce = os.urandom(32), os.urandom(16)
    epub, shared = x25519(eph, BASE), x25519(eph, pub)
    pt = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ct = _stream(shared, nonce, pt)
    mk = hmac.new(shared, b"mac", hashlib.sha256).digest()
    tag = hmac.new(mk, nonce + ct, hashlib.sha256).digest()
    h = lambda b: binascii.hexlify(b).decode()
    return {"v": 2, "p": pub_hex, "e": h(epub), "n": h(nonce), "ct": h(ct), "tag": h(tag)}


def unlock(box, passphrase):
    u = binascii.unhexlify
    shared = x25519(seed_from_pass(passphrase), u(box["e"]))
    mk = hmac.new(shared, b"mac", hashlib.sha256).digest()
    ct, nonce = u(box["ct"]), u(box["n"])
    if not hmac.compare_digest(hmac.new(mk, nonce + ct, hashlib.sha256).digest(), u(box["tag"])):
        raise ValueError("암호가 맞지 않음")
    return json.loads(_stream(shared, nonce, ct).decode("utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--brief")
    ap.add_argument("--misang")
    ap.add_argument("--ledger")
    ap.add_argument("--repo")
    ap.add_argument("--shop", action="store_true", help="가게 장(날씨·예상매출·굽는 양)도 넣기")
    ap.add_argument("--lock-pub", default="", help="이 공개키 파일로 가게 장을 잠가 넣기(공개 저장소용)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    chapters = []
    brief = load_doc(a.brief)
    if brief and brief.get("date") == a.date:
        bc = brief_chapters(brief, a.shop)
    else:
        bc = []
    shop_first = [c for c in bc if c["grp"] == "shop"]
    chapters += [c for c in shop_first if c["id"] == "today"]
    if a.shop:
        chapters += shop_chapters(load_doc(a.ledger), a.date)
    chapters += [c for c in shop_first if c["id"] != "today"]
    m = load_doc(a.misang)
    has_misang = bool(m and m.get("date") == a.date)
    # 사용자 요청(12/24): 미장 아침노트가 있는 날엔 브리프의 '미국 증시 마감' 장은 뺀다(같은 내용, 브리프 쪽이 하루 늦은 숫자)
    chapters += [c for c in bc if c["grp"] != "shop" and not (has_misang and c["title"].startswith("미국 증시"))]
    if has_misang:
        chapters += misang_chapters(m)
    chapters += flow_chapters(a.repo)

    now = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)
    book = {"date": a.date, "made": now.strftime("%Y-%m-%d %H:%M"), "chapters": chapters}
    if a.lock_pub:
        pub = open(a.lock_pub, encoding="utf-8").read().strip()
        if not re.match(r"^[0-9a-f]{64}$", pub):
            raise SystemExit("공개키 파일이 이상함: " + a.lock_pub)
        shop = [c for c in chapters if c.get("grp") == "shop"]
        book["chapters"] = [c for c in chapters if c.get("grp") != "shop"]
        if shop:
            book["locked"] = lock({"chapters": shop}, pub)
            book["lockedTitles"] = len(shop)
    elif a.shop and os.path.basename(a.out) == "latest.json":
        raise SystemExit("가게 장은 --lock-pub 없이 latest.json 에 넣지 않음(공개 저장소)")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(book, f, ensure_ascii=False, separators=(",", ":"))
    print("chapters", len(book["chapters"]), "locked", book.get("lockedTitles", 0), [c["title"] for c in book["chapters"]])


if __name__ == "__main__":
    main()
