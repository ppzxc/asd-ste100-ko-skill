#!/usr/bin/env python3
"""ste-lint-ko: ASD-STE100 원칙을 따르는 한국어 기술 문서 린터.

ASD-STE100은 영어만 정의합니다. 이 파일의 한국어 규칙은 원칙을 한국어에
맞게 적응한 것이며 공식 표준이 아닙니다. 린터는 문장 구조만 검사하고
의미가 보존되었는지는 확인하지 않습니다.

사용법:
    ste-lint-ko.py FILE...              # 파일 검사
    cat text.md | ste-lint-ko.py        # 표준 입력 검사
    ste-lint-ko.py --json FILE          # 결과를 JSON으로 출력
    ste-lint-ko.py --baseline 5 FILE    # 위반이 5개를 넘을 때만 실패
    ste-lint-ko.py --disable passive-voice,vague-reference FILE
    ste-lint-ko.py --max-words 20 FILE  # 지시문 기준(20어절) 적용
    ste-lint-ko.py --selftest

종료 코드 0: 위반 수 <= baseline. 1: 위반 수 > baseline. 2: 사용법 오류.
참고("advisory") 발견은 종료 코드를 바꾸지 않습니다. 양상 표현
("~할 수 있다", "가능성이 있다", "~로 보인다", "아마")은 헤지이며,
린터는 헤지를 절대 보고하지 않습니다. 확신은 스타일이 아니라 내용입니다.

파이썬 표준 라이브러리만 사용합니다.
"""
import argparse
import json
import re
import sys

HARD = "advisory-free"
ADVISORY = "advisory"

# 문장 길이: ASD-STE100의 지시문 20단어, 설명문 25단어를 한국어 어절
# (공백으로 구분한 토큰) 기준으로 그대로 적용합니다.
MAX_WORDS_DESCRIPTION = 25
MAX_WORDS_INSTRUCTION = 20

I = re.IGNORECASE

# 명사형 + 지원 동사를 찾을 때 쓰는 동작 명사 목록.
ACTION_NOUNS = (
    r"(?:검토|분석|조사|확인|설치|실행|적용|관리|지원|개선|최적화|작업|처리|"
    r"수정|변경|삭제|생성|업데이트|테스트|검사|평가|계획|설계|구현|배포|"
    r"모니터링|점검|검증|정리|제공|안내|요청|응답|비교|계산|변환|저장|로드|"
    r"업로드|다운로드|압축|해제|초기화|재시작|중지|시작|종료|수행|실시|진행)"
)

# (rule_id, level, pattern, message)
RULES = [
    ("semicolon", HARD, re.compile(r";"),
     "세미콜론은 ASD-STE100 규칙 8.1에서 금지합니다. 문장을 나누십시오."),
    ("marketing-adjective", HARD, re.compile(
        r"혁신적\w*|강력\w*|매끄러\w*|완벽\w*|최첨단|손쉬\w*|탁월\w*|뛰어난|"
        r"획기적\w*|압도적\w*|무결점|원활\w*|효율적\w*|고성능|차세대|혁명적\w*|"
        r"게임\s*체인저|업계\s*최고|세계\s*최고|"
        r"\b(?:seamless(?:ly)?|robust(?:ly)?|powerful|cutting[- ]edge|"
        r"effortless(?:ly)?|blazing[- ]fast|world[- ]class|"
        r"state[- ]of[- ]the[- ]art|game[- ]chang(?:ing|er))\b", I),
     "마케팅 형용사입니다. 지우거나, 주장을 뒷받침하는 측정값으로 바꾸십시오."),
    ("nominalization", HARD, re.compile(
        rf"{ACTION_NOUNS}(?:을|를)\s+(?:수행|실시|진행|제공|하다|한다|합니다|하여|"
        r"해서|한|하는|하였다|했습니다|했고|했으며|하도록|하십시오|하세요|해라)"
        rf"|{ACTION_NOUNS}(?:이|가)\s+가능(?:하다|합니다|한|하며|하여|해서|하고|했다|했습니다)"
        rf"|{ACTION_NOUNS}(?:을|를)\s+할\s+(?:수|수도|필요가)\s+(?:있다|있습니다|있으며|있고|있어)"
        rf"|{ACTION_NOUNS}(?:을|를)\s+해야\s+(?:한다|합니다)"
        r"|(?:하는|할)\s+것이\s+(?:가능|필요|바람직)(?:하다|합니다|한|하며|하여|해서|하고|했다|했습니다)"
        r"|(?:할|될)\s+필요가\s+(?:있다|있습니다|있으며|있고|있어)", I),
     "명사형 표현이 동작을 가립니다. 동사를 쓰십시오: '검토를 수행한다' 대신 '검토한다'."),
    ("officialese", HARD, re.compile(
        r"에\s+있어(?:서)?|(?:을|를)\s+통해(?:서)?|(?:과|와)\s+관련하여|"
        r"에\s+관하여|라는\s+점에서|(?:으로|로)\s+인해(?:서)?", I),
     "번역투이거나 군더더기 표현입니다. '~에서', '~로', '~ 때문에'처럼 짧게 쓰거나 문장을 나누십시오."),
    ("double-passive", HARD, re.compile(
        r"(?:되어|지어|쓰여|보여)(?:진|졌|지는|지고|지며|지면|질|짐|져|지게|지다)|되어지", I),
     "이중 피동입니다. '처리된다', '보인다'처럼 한 번만 쓰십시오."),
    ("passive-voice", ADVISORY, re.compile(
        r"[가-힣]+(?:되어|되어서|되며|되면|되므로|되도록|된다|되었다|됐다|"
        r"되었습니다|됐습니다|되고|되었고|되지만|되는|되는데)(?=[\s.!?,)]|$)"
        r"|[가-힣]+(?:어|아|여)(?:진다|졌다|지고|지면|지는|질)(?=[\s.!?,)]|$)", I),
     "수동태일 수 있습니다. 행위자를 알면 능동태로 쓰고, 행위자를 모르거나 중요하지 않으면 그대로 두십시오."),
    ("passive-agent", ADVISORY, re.compile(r"(?:에|으로)\s*(?:의해|의하여)(?:서)?", I),
     "행위자를 '~에 의해'로 덧붙였습니다. 행위자를 밝히고 능동태로 쓰십시오."),
    ("vague-reference", ADVISORY, re.compile(
        r"해당|상기|전술한|앞서\s+언급한|위에서\s+언급한|이와\s+같은|그와\s+같은", I),
     "가리키는 대상이 불명확할 수 있습니다. 파일 이름이나 항목 이름을 직접 쓰십시오."),
    ("double-negation", ADVISORY, re.compile(
        r"하지\s+않을\s+수\s+없|않을\s+수\s+없|없지\s+않|모르지\s+않|못하지\s+않|"
        r"아니지\s+않|하지\s+않으면\s+안\s+된다|하지\s+않으면\s+안\s+됩니다", I),
     "이중 부정입니다. 긍정으로 바꾸되 의무·가능의 강도는 유지하십시오."),
    ("continuative-perfect", ADVISORY, re.compile(
        r"(?:해|하여|되어)\s*왔(?:다|습니다|고|으며|지만)|"
        r"(?:해|하여|되어)\s*온\s+(?:것이다|것입니다)", I),
     "현재완료적 표현입니다. 현재 효력이 핵심이면 유지하고, 아니면 현재나 단순 과거로 쓰십시오."),
    ("long-compound", ADVISORY, re.compile(r"[가-힣]{14,}"),
     "긴 복합어입니다. 조사를 넣거나 풀어 쓰십시오(예: '고압 연료 펌프 입구 밸브')."),
    ("abbreviation", ADVISORY, re.compile(r"\b(?:etc|e\.g|i\.e|cf|vs)\.|등등", I),
     "약어나 모호한 열거 표현입니다. 필요하면 풀어 쓰거나 항목을 명시하십시오."),
]

# 한 단어, 한 뜻: 같은 개념에 여러 단어를 돌려쓰는지 검사합니다.
SYNONYM_GROUPS = [
    ("사용자", [r"사용자", r"유저", r"이용자"]),
    ("확인", [r"확인", r"검증", r"체크"]),
    ("오류", [r"오류", r"에러"]),
    ("실행", [r"실행", r"수행"]),
    ("설정", [r"설정", r"세팅"]),
]
SYNONYM_GROUPS = [(name, [re.compile(p, I) for p in pats]) for name, pats in SYNONYM_GROUPS]

FORMAL_POLITE = re.compile(
    r"(?<![아다])니다(?=[\s.!?,)]|$)"
    r"|(?:하십시오|십시오|하시기\s+바랍니다)(?=[\s.!?,)]|$)")
INFORMAL_POLITE = re.compile(r"(?:해요|예요|이에요|네요|세요|어요|아요)(?=[\s.!?,)]|$)")
PLAIN_STYLE = re.compile(
    r"(?:아니다|다니다)(?=[.!?,)]|$)|(?:하라|해라)(?=[.!?,)]|$)|"
    r"(?<!니)다(?=[.!?,)]|$)|[가-힣](?:어|아|여)라(?=[.!?,)]|$)")

DANGLING = re.compile(
    r"(?:^|\s)(?:그리고|또는|및|하지만|그러나|혹은|내지|또)\s*[,:]?\s*$|"
    r"(?:을|를)\s+[가-힣]{1,5}(?:고|며|면서|거나)\s*[,:]?\s*$")

ALL_RULE_IDS = {r[0] for r in RULES} | {
    "long-sentence", "synonym-rotation", "mixed-style", "dangling-conjunction"}

ABBREVIATIONS = {
    "e.g.", "i.e.", "etc.", "cf.", "vs.", "no.", "nr.", "mr.", "mrs.", "ms.", "dr.",
    "prof.", "fig.", "eq.", "al.", "p.", "pp.", "vol.", "ch.", "sec.", "approx.",
    "dept.", "est.", "inc.", "ltd.", "co.", "jr.", "sr.", "st.",
}

FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
LIST_MARKER = re.compile(r"^(\s{0,3})([-*+]|\d+[.)])\s+")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+")
TABLE_SEP = re.compile(r"[\s|:\-]*-[\s|:\-]*")
INLINE_CODE = re.compile(r"`[^`\n]+`")
URL = re.compile(r"https?://\S+|www\.\S+")
HTML_COMMENT = re.compile(r"<!--.*?-->")
# 인용 부호 안의 예시는 사용이 아니라 언급이므로 검사하지 않습니다.
KO_QUOTE = re.compile(r"“[^”\n]*”|‘[^’\n]*’|«[^»\n]*»")
MD_LINK_TARGET = re.compile(r"\]\([^)\s]*\)")
SENT_END = re.compile(r"[.!?…]+[\"'”’)]*(?=\s|$)")
WORD = re.compile(r"\S+")
HAS_ALNUM = re.compile(r"[0-9A-Za-z가-힣]")


def _blank(m):
    return " " * len(m.group(0))


def _mask(line):
    """같은 길이로 마스크합니다. 코드는 공백으로, URL은 한 단어로 남깁니다."""
    line = HTML_COMMENT.sub(_blank, line)
    line = INLINE_CODE.sub(_blank, line)
    line = KO_QUOTE.sub(_blank, line)
    line = MD_LINK_TARGET.sub(lambda m: "]" + " " * (len(m.group(0)) - 1), line)
    line = URL.sub(lambda m: "U" + " " * (len(m.group(0)) - 1), line)
    return line


class Block:
    """연결된 텍스트와 오프셋 -> (줄, 열) 매핑."""

    def __init__(self, kind):
        self.kind = kind  # "para", "item", "heading", "cell"
        self.text = ""
        self.spans = []  # (offset_in_text, lineno, col_in_line)
        self.last_line = None

    def add(self, piece, lineno, col):
        if self.text:
            self.text += " "
        self.spans.append((len(self.text), lineno, col))
        self.text += piece
        self.last_line = lineno

    def where(self, offset):
        cur = self.spans[0]
        for span in self.spans:
            if span[0] <= offset:
                cur = span
            else:
                break
        return cur[1], cur[2] + (offset - cur[0]) + 1


def _blocks(text):
    lines = text.split("\n")
    blocks = []
    cur = None
    fence = None
    start = 0
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                start = j + 1
                break

    def close():
        nonlocal cur
        if cur is not None and cur.text.strip():
            blocks.append(cur)
        cur = None

    item_indent = None
    for idx in range(start, len(lines)):
        lineno = idx + 1
        raw = lines[idx]
        fm = FENCE.match(raw)
        if fence:
            if fm and fm.group(1)[0] == fence[0] and len(fm.group(1)) >= len(fence):
                fence = None
            continue
        if fm:
            close()
            fence = fm.group(1)
            continue
        line = _mask(raw)
        # 블록 인용 표시를 제거하되 열 위치는 유지합니다.
        bq = re.match(r"^(\s*(?:>\s?)+)", line)
        if bq:
            line = " " * len(bq.group(1)) + line[len(bq.group(1)):]
        if not line.strip():
            close()
            item_indent = None
            continue
        if HEADING.match(line):
            close()
            h = Block("heading")
            m = HEADING.match(line)
            h.add(line[m.end():].rstrip(), lineno, m.end())
            blocks.append(h)
            continue
        if line.lstrip().startswith("|"):
            close()
            if TABLE_SEP.fullmatch(line.strip()):
                continue
            pos = line.index("|") + 1
            for cell in line[pos:].split("|"):
                stripped = cell.strip()
                if stripped and not re.fullmatch(r":?-{2,}:?", stripped):
                    b = Block("cell")
                    b.add(stripped, lineno, pos + cell.index(stripped))
                    blocks.append(b)
                pos += len(cell) + 1
            continue
        lm = LIST_MARKER.match(line)
        if lm:
            close()
            cur = Block("item")
            item_indent = lm.end()
            cur.add(line[lm.end():].rstrip(), lineno, lm.end())
            continue
        if cur is None:
            cur = Block("para")
        indent = len(line) - len(line.lstrip())
        if cur.kind == "item" and item_indent is not None and indent < 2 and not bq:
            close()
            cur = Block("para")
            item_indent = None
        cur.add(line.strip(), lineno, indent)
    close()
    return blocks


def _sentences(text):
    """문장별 (start, end). 약어와 소수점은 문장을 나누지 않습니다."""
    out = []
    start = 0
    for m in SENT_END.finditer(text):
        before = text[start:m.start() + 1]
        tokens = before.split()
        last = tokens[-1].lower() if tokens else ""
        if m.group(0).startswith(".") and (
                last in ABBREVIATIONS or re.fullmatch(r"\d+\.", last)
                or re.fullmatch(r"[a-z]\.", last)):
            continue
        out.append((start, m.end()))
        start = m.end()
    if text[start:].strip():
        out.append((start, len(text)))
    return out


def count_words(text):
    return sum(1 for w in WORD.findall(text) if HAS_ALNUM.search(w))


def _finding(filename, lineno, col, rule, level, message, match):
    return {"file": filename, "line": lineno, "col": col, "rule": rule,
            "level": level, "message": message, "match": match}


def lint(text, filename="<stdin>", max_words=MAX_WORDS_DESCRIPTION, disabled=frozenset()):
    findings = []
    words_total = 0
    blocks = _blocks(text)
    first_hit = {}  # (그룹, 패턴) -> (block, offset, match)
    style_hits = {}  # 스타일 이름 -> (block 순서, block, offset, match)

    for bi, b in enumerate(blocks):
        words_total += count_words(b.text)
        for s, e in _sentences(b.text):
            sent = b.text[s:e]
            n = count_words(sent)
            if n > max_words and b.kind != "heading":
                ln, col = b.where(s + len(sent) - len(sent.lstrip()))
                findings.append(_finding(
                    filename, ln, col, "long-sentence", HARD,
                    f"{n}어절 문장입니다(기준 {max_words}어절). 문장을 나누십시오.",
                    sent.strip()[:60]))
        for rule, level, pat, msg in RULES:
            for m in pat.finditer(b.text):
                ln, col = b.where(m.start())
                findings.append(_finding(filename, ln, col, rule, level, msg, m.group(0)))
        for gi, (_, pats) in enumerate(SYNONYM_GROUPS):
            for pi, pat in enumerate(pats):
                m = pat.search(b.text)
                if m and (gi, pi) not in first_hit:
                    first_hit[(gi, pi)] = (b, m.start(), m.group(0))
        if b.kind != "heading":
            for style, pat in (("formal", FORMAL_POLITE), ("informal", INFORMAL_POLITE),
                               ("plain", PLAIN_STYLE)):
                if style not in style_hits:
                    m = pat.search(b.text)
                    if m:
                        style_hits[style] = (bi, b, m.start(), m.group(0))
        if b.kind == "item":
            m = DANGLING.search(b.text)
            if m:
                ln, col = b.where(m.start())
                findings.append(_finding(
                    filename, ln, col, "dangling-conjunction", HARD,
                    "목록 항목이 접속사나 연결 어미로 끝납니다. 항목을 완결하거나 조건을 문장으로 쓰십시오.",
                    m.group(0).strip()))

    for gi, (name, pats) in enumerate(SYNONYM_GROUPS):
        hits = sorted(
            ((first_hit[(gi, pi)], pi) for pi in range(len(pats)) if (gi, pi) in first_hit),
            key=lambda h: h[0][0].where(h[0][1]))
        if len(hits) >= 2:
            (b, off, word), _ = hits[1]
            ln, col = b.where(off)
            used = ", ".join(h[0][2] for h in hits)
            findings.append(_finding(
                filename, ln, col, "synonym-rotation", HARD,
                f"'{name}'에 여러 단어를 썼습니다({used}). 한 개념에는 한 단어만 쓰십시오.", word))

    if len(style_hits) >= 2:
        ordered = sorted(style_hits.items(), key=lambda kv: (kv[1][0], kv[1][2]))
        second_style, (_, b, off, word) = ordered[1]
        ln, col = b.where(off)
        names = {"formal": "합니다체", "informal": "해요체", "plain": "한다체"}
        used = ", ".join(names[s] for s, _ in ordered)
        findings.append(_finding(
            filename, ln, col, "mixed-style", HARD,
            f"한 문서에 여러 말투가 섞였습니다({used}). 한 말투만 쓰십시오.", word))

    findings = [f for f in findings if f["rule"] not in disabled]
    findings.sort(key=lambda f: (f["file"], f["line"], f["col"]))
    return findings, words_total


def report(findings, words_total, as_json, hard_count, baseline):
    if as_json:
        print(json.dumps({
            "violations": findings, "count": len(findings), "hard_count": hard_count,
            "baseline": baseline, "words": words_total,
            "per_100_words": round(100 * len(findings) / words_total, 2) if words_total else 0,
        }, ensure_ascii=False, indent=2))
        return
    for f in findings:
        lvl = "위반" if f["level"] == HARD else "참고"
        print(f'{f["file"]}:{f["line"]}:{f["col"]}: [{f["rule"]}] ({lvl}) '
              f'{f["message"]} — "{f["match"]}"')
    print(f"\n{len(findings)}개 발견 ({hard_count}개 위반, 기준 {baseline}), {words_total}개 어절.")


def _rule_list(value):
    values = {v.strip() for v in value.split(",") if v.strip()}
    unknown = values - ALL_RULE_IDS
    if unknown:
        raise argparse.ArgumentTypeError("알 수 없는 규칙: " + ", ".join(sorted(unknown)))
    return values


def _non_negative_int(value):
    try:
        n = int(value)
    except ValueError:
        n = -1
    if n < 0:
        raise argparse.ArgumentTypeError("0 이상의 정수를 입력하십시오")
    return n


def selftest():
    def rules(text, **kw):
        return [f["rule"] for f in lint(text, **kw)[0]]

    cases = [
        ("파일을 연다; 경로를 읽는다.", "semicolon"),
        ("이 도구는 매끄러운 통합을 제공한다.", "marketing-adjective"),
        ("파일 검토를 수행한다.", "nominalization"),
        ("파일 확인이 가능하다.", "nominalization"),
        ("파일을 확인하는 것이 가능하다.", "nominalization"),
        ("검토할 필요가 있다.", "nominalization"),
        ("이 작업에 있어서 먼저 파일을 연다.", "officialese"),
        ("이 도구를 통해 파일을 읽는다.", "officialese"),
        ("오류로 인해 작업이 멈췄다.", "officialese"),
        ("파일이 처리되어진다.", "double-passive"),
        ("파일이 처리된다.", "passive-voice"),
        ("파일이 서버에 의해 삭제된다.", "passive-agent"),
        ("해당 파일을 연다.", "vague-reference"),
        ("이 작업을 하지 않을 수 없다.", "double-negation"),
        ("이 기능은 개선되어 왔다.", "continuative-perfect"),
        ("고압연료펌프입구밸브어셈블리", "long-compound"),
        ("파일을 확인한다. 파일을 검증한다.", "synonym-rotation"),
        ("사용자가 로그인한다. 유저가 목록을 본다.", "synonym-rotation"),
        ("파일을 엽니다. 파일을 읽는다.", "mixed-style"),
        ("- 파일을 열고\n- 경로를 저장한다.", "dangling-conjunction"),
        (" ".join(["단어"] * 26) + ".", "long-sentence"),
    ]
    for text, expected in cases:
        got = rules(text)
        assert expected in got, (text, expected, got)

    clean = [
        # 헤지는 그대로 둡니다.
        "요청이 실패했을 수 있습니다.",
        "원인은 오래된 클라이언트일 수 있습니다.",
        "서버가 아직 실행 중일 수도 있습니다.",
        "원인은 데이터 형식일 가능성이 있습니다.",
        "요청이 실패한 것으로 보입니다.",
        "아마 오류일 것입니다.",
        # 약어와 소수점은 문장을 나누지 않습니다.
        "예: 파일 e.g. 데이터를 연다. 그리고 읽는다.",
        # 코드와 URL은 세지 않습니다.
        "`검토를 수행한다; 매끄러운` 코드를 실행한다.",
        "```\n검토를 수행한다; 매끄러운.\n```\n파일을 연다.",
        "자세한 내용은 https://example.com/a;b 를 본다.",
        # 한 개념에는 한 단어.
        "파일을 확인한다. 경로를 확인한다.",
        # 인용 부호 안은 언급이므로 검사하지 않습니다.
        "“파일 검토를 수행한다; 매끄러운”이라고 쓰지 않는다.",
        # 자연스러운 문장.
        "파일을 열고 경로를 저장한다.",
    ]
    for text in clean:
        got = [f for f in lint(text)[0] if f["level"] == HARD]
        assert not got, (text, got)
    for text in clean[:6]:
        assert not lint(text)[0], (text, lint(text)[0])

    assert len(_sentences("예: 파일 e.g. 데이터를 연다. 시작한다.")) == 2
    assert count_words(_mask("파일을 `foo bar` 연다 — 지금.")) == 3
    assert "long-sentence" not in rules(" ".join(["단어"] * 20) + ".", max_words=25)
    assert "long-sentence" in rules(" ".join(["단어"] * 21) + ".", max_words=MAX_WORDS_INSTRUCTION)
    assert not rules("파일이 처리된다.", disabled={"passive-voice"})
    f = lint("문장.\n\n파일 검토를 수행한다.")[0][0]
    assert (f["line"], f["col"]) == (3, 4), f
    t = lint("| 열 | 내용 |\n|---|---|\n| a | 이 기능은 혁신적이다. |")[0]
    assert t and t[0]["line"] == 3 and t[0]["rule"] == "marketing-adjective", t
    print("selftest ok")
    return 0


def main(argv):
    parser = argparse.ArgumentParser(
        description="ASD-STE100 원칙을 따르는 한국어 기술 문서 린터(비공식 적응판)")
    parser.add_argument("paths", nargs="*", metavar="FILE")
    parser.add_argument("--json", action="store_true", help="결과를 JSON으로 출력")
    parser.add_argument("--baseline", type=_non_negative_int, default=0, metavar="N",
                        help="위반이 N개를 넘을 때만 실패(기본 0)")
    parser.add_argument("--disable", type=_rule_list, action="append", default=[], metavar="IDS",
                        help="규칙 비활성화, 쉼표로 구분")
    parser.add_argument("--max-words", type=_non_negative_int, default=MAX_WORDS_DESCRIPTION,
                        metavar="N",
                        help=f"문장당 어절 기준(기본 {MAX_WORDS_DESCRIPTION}, 지시문은 {MAX_WORDS_INSTRUCTION})")
    parser.add_argument("--selftest", action="store_true", help="내장 테스트 실행")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    disabled = set().union(*args.disable) if args.disable else set()
    findings, words = [], 0
    sources = args.paths or ["-"]
    for path in sources:
        try:
            text = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
        except OSError as e:
            print(f"오류: {e}", file=sys.stderr)
            return 2
        f, w = lint(text, "<stdin>" if path == "-" else path, args.max_words, disabled)
        findings += f
        words += w
    hard = sum(1 for f in findings if f["level"] == HARD)
    report(findings, words, args.json, hard, args.baseline)
    return 1 if hard > args.baseline else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
