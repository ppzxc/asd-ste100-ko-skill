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
    r"모니터링|점검|검증|정리|안내|요청|응답|비교|계산|변환|저장|로드|"
    r"업로드|다운로드|압축|해제|초기화|재시작|중지|시작|종료|수행|실시|진행)"
)
# "가능하다" 패턴에서 제외할 일반 목적어 명사. "이 작업이 가능하다"는
# 명사형이 아니라 정상 문장이므로 잡지 않습니다.
PLAIN_ACTION_NOUNS = (
    r"(?:검토|분석|조사|확인|설치|실행|적용|관리|지원|개선|최적화|처리|"
    r"수정|변경|삭제|생성|업데이트|테스트|검사|평가|계획|설계|구현|배포|"
    r"모니터링|점검|검증|정리|안내|요청|응답|비교|계산|변환|저장|로드|"
    r"업로드|다운로드|압축|해제|초기화|재시작|중지|시작|종료|수행|실시|진행)"
)

# (rule_id, level, pattern, message)
RULES = [
    ("semicolon", HARD, re.compile(r";"),
     "세미콜론은 ASD-STE100 규칙 8.1에서 금지합니다. 문장을 나누십시오."),
    ("marketing-adjective", HARD, re.compile(
        r"혁신적\w*|강력\w*|매끄[러럽]\w*|완벽\w*|최첨단|손[쉬쉽]\w*|탁월\w*|"
        r"뛰어난|뛰어나\w*|획기적\w*|압도적\w*|무결점|원활\w*|효율적\w*|고성능|"
        r"차세대|혁명적\w*|게임\s*체인저|업계\s*최고|세계\s*최고|"
        r"(?<![A-Za-z])(?:seamless(?:ly)?|robust(?:ly)?|powerful|cutting[- ]edge|"
        r"effortless(?:ly)?|blazing[- ]fast|world[- ]class|"
        r"state[- ]of[- ]the[- ]art|game[- ]chang(?:ing|er))(?![A-Za-z])", I),
     "마케팅 형용사입니다. 지우거나, 주장을 뒷받침하는 측정값으로 바꾸십시오."),
    ("nominalization", HARD, re.compile(
        rf"{ACTION_NOUNS}(?:을|를)\s+(?:수행|실시|진행)(?:하다|한다|합니다|하여|"
        r"해서|한|하는|하였다|했습니다|했고|했으며|하도록|하십시오|하세요|해라)"
        rf"|{PLAIN_ACTION_NOUNS}(?:이|가)\s+가능(?:하다|합니다|한|하며|하여|해서|하고|했다|했습니다)"
        rf"|{PLAIN_ACTION_NOUNS}(?:을|를)\s+할\s+(?:수|수도)\s+(?:있다|있습니다|있으며|있고|있어)"
        r"|(?:하는|할)\s+것이\s+(?:가능|필요)(?:하다|합니다|한|하며|하여|해서|하고|했다|했습니다)"
        r"|(?:할|될)\s+필요가\s+(?:있다|있습니다|있으며|있고|있어)", I),
     "명사형 표현이 동작을 가립니다. 동사를 쓰십시오: '검토를 수행한다' 대신 '검토한다'."),
    ("officialese", HARD, re.compile(
        r"(?:작업|처리|경우|과정|단계|구현|설계|사용|실행|검토|분석|관점|측면|문제|상황)에\s+있어(?:서)?|"
        r"(?:을|를)\s+통해(?:서)?|(?:과|와)\s+관련하여|에\s+관하여|라는\s+점에서|"
        r"(?:으로|로)\s+인해(?:서)?", I),
     "번역투이거나 군더더기 표현입니다. '~에서', '~로', '~ 때문에'처럼 짧게 쓰거나 문장을 나누십시오."),
    ("double-passive", HARD, re.compile(
        r"(?:되어|지어|쓰여|보여|열려|닫혀|잊혀|불려)"
        r"(?:집니다|집니까|졌습니다|졌다|졌어요|지는|지고|지며|지면|지므로|지지만|지는데|"
        r"지도록|지게|질|짐|져|지다|진다|진|졌)", I),
     "이중 피동입니다. '처리된다', '보인다'처럼 한 번만 쓰십시오."),
    ("passive-voice", ADVISORY, re.compile(
        r"[가-힣]+(?:되어|되어서|되며|되면|되므로|되도록|되고|되었고|되지만|되는|되는데|"
        r"된다|되었다|됐다|되었습니다|됐습니다|되었어요|됐어요|됩니다|됩니까|"
        r"졌습니다|졌다|졌어요|돼요|돼서|돼|될|지어|쓰여|보여)"
        r"(?=[\s.!?,)]|$)"
        r"|[가-힣]+(?<!가)집니다(?=[\s.!?,)]|$)"
        r"|[가-힣]+(?:어|아|여)(?:진다|졌다|지고|지면|지는|질|졌습니다|졌어요|져요)"
        r"(?=[\s.!?,)]|$)", I),
     "수동태일 수 있습니다. 행위자를 알면 능동태로 쓰고, 행위자를 모르거나 중요하지 않으면 그대로 두십시오."),
    ("passive-agent", ADVISORY, re.compile(
        r"에\s*(?:의해(?:서)?|의하여(?:서)?|의한)", I),
     "행위자를 '~에 의해'로 덧붙였습니다. 행위자를 밝히고 능동태로 쓰십시오."),
    ("vague-reference", ADVISORY, re.compile(
        r"해당(?!합|하(?:다|여|지|고|면|게|였|겠|시|실|는\s+것|지\s+않)|되|없|할)|"
        r"상기(?!하|시|되)|전술한|앞서\s+언급한|위에서\s+언급한|이와\s+같은|그와\s+같은", I),
     "가리키는 대상이 불명확할 수 있습니다. 파일 이름이나 항목 이름을 직접 쓰십시오."),
    ("double-negation", ADVISORY, re.compile(
        r"하지\s+않을\s+수\s+없|않을\s+수\s+없|없지\s+않|모르지\s+않|못하지\s+않|"
        r"아니지\s+않|(?:[가-힣]+지)\s+않으면\s+안\s*(?:된다|됩니다|될\s+것이다|돼요)", I),
     "이중 부정입니다. 긍정으로 바꾸되 의무·가능의 강도는 유지하십시오."),
    ("continuative-perfect", ADVISORY, re.compile(
        r"[가-힣]*(?:아|어|여|해|와|워|서|써|켜|쳐|져|봐|줘|려|녀)\s*왔"
        r"(?:다|습니다|어요|고|으며|지만|는데|죠|지)|"
        r"[가-힣]*(?:아|어|여|해|와|워|서|써|켜|쳐|져|봐|줘|려|녀)\s*온\s+"
        r"(?:것이다|것입니다)", I),
     "현재완료적 표현입니다. 현재 효력이 핵심이면 유지하고, 아니면 현재나 단순 과거로 쓰십시오."),
    ("long-compound", ADVISORY, re.compile(r"[가-힣]{14,}"),
     "긴 복합어입니다. 조사를 넣거나 풀어 쓰십시오(예: '고압 연료 펌프 입구의 밸브 어셈블리')."),
    ("abbreviation", ADVISORY, re.compile(r"\b(?:etc|e\.g|i\.e|cf|vs)\.|등등", I),
     "약어나 모호한 열거 표현입니다. 필요하면 풀어 쓰거나 항목을 명시하십시오."),
]

# 한 단어, 한 뜻: 같은 개념에 여러 단어를 돌려쓰는지 검사합니다.
# 의미가 구분되는 쌍은 hard gate에서 빼고 참고로만 표시합니다.
SYNONYM_GROUPS = [
    ("사용자", [r"사용자", r"유저", r"이용자"], HARD),
    ("오류", [r"오류", r"에러"], HARD),
    ("설정", [r"설정", r"세팅"], HARD),
    ("확인", [r"확인", r"체크(?!섬|박스|리스트|아웃|포인트)"], HARD),
    ("확인/검증", [r"확인", r"검증"], ADVISORY),
    ("실행/수행", [r"실행", r"수행"], ADVISORY),
]
SYNONYM_GROUPS = [(name, [re.compile(p, I) for p in pats], level)
                  for name, pats, level in SYNONYM_GROUPS]

# 받침이 ㄴ(종성 4)인 음절과 ㅂ(종성 17)인 음절을 정확한 문자 집합으로
# 만듭니다. '습니다/ㅂ니다'와 '한다/간다'를 명사 '람다', '지니다'와
# 구분하려면 표면 문자열만으로는 부족하기 때문입니다.
_HANGUL_SYLLABLES = range(0xAC00, 0xD7A4)
_JONG_N = "".join(chr(cp) for cp in _HANGUL_SYLLABLES if (cp - 0xAC00) % 28 == 4)
_JONG_B = "".join(chr(cp) for cp in _HANGUL_SYLLABLES if (cp - 0xAC00) % 28 == 17)
_STYLE_END = r"(?=[.!?…]|\s*$)"

FORMAL_POLITE = re.compile(
    r"[" + _JONG_B + r"]니다" + _STYLE_END
    + r"|(?:하십시오|십시오|하시기\s+바랍니다)" + _STYLE_END)
INFORMAL_POLITE = re.compile(
    r"[가-힣]*(?:해요|예요|이에요|네요|세요|어요|아요|돼요|줘요|려요|져요|"
    r"써요|워요|와요|가요|나요|까요|죠|지요|봐요|드려요)" + _STYLE_END)
PLAIN_STYLE = re.compile(
    r"(?:한다|된다|이다|있다|없다|아니다|다니다|였다|이었다|하라|해라|가라|보라|"
    r"쓰라|오라|서라|두라|마라|좋다|크다|작다|많다|적다|같다|빠르다|느리다|"
    r"쉽다|어렵다|중요하다|필요하다|가능하다)" + _STYLE_END
    + r"|[" + _JONG_N + r"]다" + _STYLE_END)

DANGLING = re.compile(
    r"(?<!\S)(?:그리고|또는|및|하지만|그러나|혹은|내지|또)(?=\s*[,:]?\s*$)|"
    r"([가-힣]{1,10}(?:고|며|면서|거나))(?=\s*[,:]?\s*$)")
NOUN_CONNECTIVE = re.compile(
    r"(?:참고|경고|보고|권고|비고|공고|재고|창고|사고|원고|출고|입고|광고|예고|신고|최고)$")
HEDGE_PASSIVE = re.compile(r"^(?:추정|예상|판단|추론|가능|기대)")
STATE_CHANGE = re.compile(
    r"^(?:길어|짧아|없어|커|작아|많아|적어|높아|낮아|빨라|느려|좋아|나빠|"
    r"달라|사라|늘어|줄어|밝아|어두워|강해|약해|쉬워|어려워|가까워|멀어)"
    r"(?:지|질|짐|져|졌|진|집니다|졌습니다|졌어요|져요)")

ALL_RULE_IDS = {r[0] for r in RULES} | {
    "long-sentence", "synonym-rotation", "mixed-style", "dangling-conjunction"}

ABBREVIATIONS = {
    "e.g.", "i.e.", "etc.", "cf.", "vs.", "no.", "nr.", "mr.", "mrs.", "ms.", "dr.",
    "prof.", "fig.", "eq.", "al.", "p.", "pp.", "vol.", "ch.", "sec.", "approx.",
    "dept.", "est.", "inc.", "ltd.", "co.", "jr.", "sr.", "st.",
}

FENCE_OPEN = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")
FENCE_CLOSE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
LIST_MARKER = re.compile(r"^( *)([-*+]|\d{1,9}[.)])[ \t]+")
HEADING = re.compile(r"^( {0,3}#{1,6})[ \t]+")
TABLE_SEP = re.compile(r"[\s|:\-]*-[\s|:\-]*")
URL = re.compile(r"https?://\S+|www\.\S+")
QUOTE = re.compile(
    r"“[^”\n]*”|‘[^’\n]*’|«[^»\n]*»|「[^」\n]*」|『[^』\n]*』|\"[^\"\n]*\"")
MD_LINK_TARGET = re.compile(r"\]\((?:[^()\n]|\([^()\n]*\))*\)")
HTML_ENTITY = re.compile(
    r"&(?:[A-Za-z][A-Za-z0-9]{1,31}|#[0-9]{1,7}|#[xX][0-9A-Fa-f]{1,6});")
SENT_END = re.compile(r"[.!?…]+[\"'”’)\]*_]*(?=\s|$)")
WORD = re.compile(r"\S+")
HAS_ALNUM = re.compile(r"[0-9A-Za-z가-힣]")
BLOCKQUOTE = re.compile(r" {0,3}> ?")


def _blank(m):
    return " " * len(m.group(0))


def _mask_code_spans(line):
    """CommonMark 인라인 코드 스팬을 같은 길이의 공백으로 바꿉니다."""
    chars = list(line)
    i = 0
    n = len(line)
    while i < n:
        if line[i] != "`":
            i += 1
            continue
        j = i
        while j < n and line[j] == "`":
            j += 1
        run = j - i
        k = j
        closed = False
        while k < n:
            if line[k] != "`":
                k += 1
                continue
            m = k
            while m < n and line[m] == "`":
                m += 1
            if m - k == run:
                for p in range(i, m):
                    chars[p] = " "
                i = m
                closed = True
                break
            k = m
        if not closed:
            i = j
    return "".join(chars)


def _mask_comments(line, in_comment):
    chars = list(line)
    i = 0
    n = len(line)
    while i < n:
        if in_comment:
            end = line.find("-->", i)
            if end == -1:
                for p in range(i, n):
                    chars[p] = " "
                return "".join(chars), True
            for p in range(i, end + 3):
                chars[p] = " "
            i = end + 3
            in_comment = False
        else:
            start = line.find("<!--", i)
            if start == -1:
                break
            end = line.find("-->", start + 4)
            if end == -1:
                for p in range(start, n):
                    chars[p] = " "
                return "".join(chars), True
            for p in range(start, end + 3):
                chars[p] = " "
            i = end + 3
    return "".join(chars), False


def _mask_line(line, in_comment=False):
    """같은 길이로 마스크합니다. 코드는 공백, URL은 한 어절로 남깁니다."""
    line = _mask_code_spans(line)
    line = QUOTE.sub(_blank, line)
    line, in_comment = _mask_comments(line, in_comment)
    line = MD_LINK_TARGET.sub(lambda m: "]" + " " * (len(m.group(0)) - 1), line)
    line = URL.sub(lambda m: "U" + " " * (len(m.group(0)) - 1), line)
    line = HTML_ENTITY.sub(_blank, line)
    return line, in_comment


def _mask(line):
    return _mask_line(line)[0]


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


def _frontmatter_end(lines):
    if not lines or lines[0].strip() != "---":
        return 0
    for j in range(1, len(lines)):
        if lines[j].strip() != "---":
            continue
        interior = lines[1:j]
        has_key = any(re.match(r"^[A-Za-z0-9_.-]+\s*:", line) for line in interior)
        valid = all(
            not line.strip() or line.lstrip().startswith("#")
            or re.match(r"^[A-Za-z0-9_.-]+\s*:", line)
            for line in interior
        )
        return j + 1 if has_key and valid else 0
    return 0


def _quote_prefix(raw):
    pos = 0
    depth = 0
    while True:
        m = BLOCKQUOTE.match(raw, pos)
        if not m:
            break
        pos = m.end()
        depth += 1
    return depth, pos, raw[pos:]


def _table_separator(line):
    stripped = line.strip()
    return "|" in stripped and bool(re.fullmatch(r"[\s|:\-]*-[\s|:\-]*", stripped))


def _add_table_cells(blocks, line, lineno, pos):
    stripped_line = line.strip()
    start = 0
    if stripped_line.startswith("|"):
        start = line.index("|") + 1
    part = line[start:]
    offset = pos + start
    for cell in part.split("|"):
        stripped = cell.strip()
        if stripped and not re.fullmatch(r":?-{2,}:?", stripped):
            b = Block("cell")
            b.add(stripped, lineno, offset + cell.index(stripped))
            blocks.append(b)
        offset += len(cell) + 1


def _blocks(text):
    lines = text.splitlines()
    start = _frontmatter_end(lines)
    blocks = []
    cur = None
    fence = None  # (char, length, quote_depth)
    in_comment = False
    quote_depth = 0

    def close():
        nonlocal cur
        if cur is not None and cur.text.strip():
            blocks.append(cur)
        cur = None

    for idx in range(start, len(lines)):
        lineno = idx + 1
        raw = lines[idx]
        qd, pos, content_raw = _quote_prefix(raw)

        if fence is not None:
            if qd < fence[2]:
                fence = None
            elif qd == fence[2]:
                cm = FENCE_CLOSE.match(content_raw)
                if cm and cm.group(1)[0] == fence[0] and len(cm.group(1)) >= fence[1]:
                    fence = None
                continue
            else:
                continue

        if not raw.strip():
            close()
            continue

        if qd != quote_depth:
            close()
            quote_depth = qd

        line, in_comment = _mask_line(content_raw, in_comment)

        if not line.strip():
            # 인라인 코드만 있는 줄은 빈 줄이 아니다. 블록을 이어 간다.
            if cur is None:
                cur = Block("para")
            cur.add("", lineno, pos)
            continue

        fm = FENCE_OPEN.match(content_raw)
        if fm:
            run = fm.group(2)
            info = fm.group(3)
            if not (run[0] == "`" and "`" in info):
                close()
                fence = (run[0], len(run), qd)
                continue

        heading = HEADING.match(line)
        if heading:
            close()
            h = Block("heading")
            h.add(line[heading.end():].rstrip(), lineno, pos + heading.end())
            blocks.append(h)
            continue

        stripped = line.strip()
        if stripped.startswith("|") or ("|" in stripped and " | " in line):
            if _table_separator(stripped):
                continue
            close()
            _add_table_cells(blocks, line, lineno, pos)
            continue
        if _table_separator(stripped):
            continue

        lm = LIST_MARKER.match(line)
        if lm:
            close()
            cur = Block("item")
            cur.add(line[lm.end():].rstrip(), lineno, pos + lm.end())
            continue

        if cur is None:
            cur = Block("para")
        indent = len(line) - len(line.lstrip())
        cur.add(stripped, lineno, pos + indent)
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
        last_clean = last.lstrip("([{\"'“‘")
        if m.group(0).startswith(".") and (
                last_clean in ABBREVIATIONS or re.fullmatch(r"[a-z]\.", last_clean)):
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


def _overlaps(span, spans):
    return any(span[0] < end and start < span[1] for start, end in spans)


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
        double_spans = []
        for rule, level, pat, msg in RULES:
            for m in pat.finditer(b.text):
                word = m.group(0)
                if rule == "double-passive":
                    double_spans.append(m.span())
                if rule == "passive-voice":
                    if HEDGE_PASSIVE.match(word) or STATE_CHANGE.match(word):
                        continue
                    if _overlaps(m.span(), double_spans):
                        continue
                ln, col = b.where(m.start())
                findings.append(_finding(filename, ln, col, rule, level, msg, word))
        for gi, (_, pats, level) in enumerate(SYNONYM_GROUPS):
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
                word = m.group(1) or m.group(0)
                if not (m.group(1) and NOUN_CONNECTIVE.search(word)):
                    off = m.start(1) if m.group(1) else m.start()
                    ln, col = b.where(off)
                    findings.append(_finding(
                        filename, ln, col, "dangling-conjunction", HARD,
                        "목록 항목이 접속사나 연결 어미로 끝납니다. 항목을 완결하거나 조건을 문장으로 쓰십시오.",
                        word))

    for gi, (name, pats, level) in enumerate(SYNONYM_GROUPS):
        hits = sorted(
            ((first_hit[(gi, pi)], pi) for pi in range(len(pats)) if (gi, pi) in first_hit),
            key=lambda h: h[0][0].where(h[0][1]))
        if len(hits) >= 2:
            (b, off, word), _ = hits[1]
            ln, col = b.where(off)
            used = ", ".join(h[0][2] for h in hits)
            findings.append(_finding(
                filename, ln, col, "synonym-rotation", level,
                f"'{name}'에 여러 단어를 썼습니다({used}). 한 개념에는 한 단어만 쓰십시오.", word))

    if len(style_hits) >= 2:
        ordered = sorted(style_hits.items(), key=lambda kv: (kv[1][0], kv[1][2]))
        second_style, (_, b, off, word) = ordered[1]
        ln, col = b.where(off)
        names = {"formal": "격식체", "informal": "해요체", "plain": "한다체"}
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


def _positive_int(value):
    try:
        n = int(value)
    except ValueError:
        n = 0
    if n < 1:
        raise argparse.ArgumentTypeError("1 이상의 정수를 입력하십시오")
    return n


def selftest():
    def rules(text, **kw):
        return [f["rule"] for f in lint(text, **kw)[0]]

    def hard(text, **kw):
        return [f for f in lint(text, **kw)[0] if f["level"] == HARD]

    cases = [
        ("파일을 연다; 경로를 읽는다.", "semicolon"),
        ("이 도구는 매끄러운 통합을 제공한다.", "marketing-adjective"),
        ("이 도구는 매끄럽게 연결된다.", "marketing-adjective"),
        ("이 도구는 손쉽게 설정된다.", "marketing-adjective"),
        ("이 기능은 뛰어나다.", "marketing-adjective"),
        ("seamless하게 연결된다.", "marketing-adjective"),
        ("파일 검토를 수행한다.", "nominalization"),
        ("파일 확인이 가능하다.", "nominalization"),
        ("파일을 확인하는 것이 가능하다.", "nominalization"),
        ("검토할 필요가 있다.", "nominalization"),
        ("이 작업에 있어서 먼저 파일을 연다.", "officialese"),
        ("이 도구를 통해 파일을 읽는다.", "officialese"),
        ("오류로 인해 작업이 멈췄다.", "officialese"),
        ("파일이 처리되어진다.", "double-passive"),
        ("결과가 보여집니다.", "double-passive"),
        ("파일이 처리된다.", "passive-voice"),
        ("파일이 삭제됩니다.", "passive-voice"),
        ("파일이 서버에 의해 삭제된다.", "passive-agent"),
        ("파일이 서버에 의한 것이다.", "passive-agent"),
        ("해당 파일을 연다.", "vague-reference"),
        ("이 작업을 하지 않을 수 없다.", "double-negation"),
        ("파일을 읽지 않으면 안 된다.", "double-negation"),
        ("이 기능은 개선되어 왔다.", "continuative-perfect"),
        ("우리는 보고서를 받아 왔다.", "continuative-perfect"),
        ("고압연료펌프입구밸브어셈블리", "long-compound"),
        ("파일을 확인한다. 파일을 검증한다.", "synonym-rotation"),
        ("사용자가 로그인한다. 유저가 목록을 본다.", "synonym-rotation"),
        ("파일을 엽니다. 파일을 읽는다.", "mixed-style"),
        ("파일을 엽니다. 결과가 표시돼요.", "mixed-style"),
        ("- 파일을 열고\n- 경로를 저장한다.", "dangling-conjunction"),
        ("- 항목을 확인 및", "dangling-conjunction"),
        (" ".join(["단어"] * 26) + ".", "long-sentence"),
        ("파일을 확인한다. 등등 확인한다.", "abbreviation"),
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
        "원인으로 추정된다.",
        # 약어와 소수점은 문장을 나누지 않습니다.
        "예: 파일 e.g. 데이터를 연다. 그리고 읽는다.",
        # 코드, URL, HTML 엔티티.
        "`검토를 수행한다; 매끄러운` 코드를 실행한다.",
        "``검토를 수행한다 ` 매끄러운`` 코드를 실행한다.",
        "```\n검토를 수행한다; 매끄러운.\n```\n파일을 연다.",
        "> ```\n> 파일을 연다; 경로를 읽는다.\n> ```\n파일을 연다.",
        "자세한 내용은 https://example.com/a;b 를 본다.",
        "값은 &amp; 기호로 구분한다.",
        "<!-- 파일 검토를 수행한다; 매끄러운 --> 파일을 연다.",
        # 한 개념에는 한 단어.
        "파일을 확인한다. 경로를 확인한다.",
        # 인용 부호 안은 언급이므로 검사하지 않습니다.
        "“파일 검토를 수행한다; 매끄러운”이라고 쓰지 않는다.",
        "『파일 검토를 수행한다; 매끄러운』이라고 쓰지 않는다.",
        '이 문장은 "파일을 삭제한다."로 고칩니다.',
        # 오탐 방지.
        "파일이 이 폴더에 있어서 바로 읽는다.",
        "데이터가 캐시에 있어 응답이 빠르다.",
        "| AWS 람다 | 함수를 실행합니다. |",
        "요청마다, 토큰을 검사합니다.",
        "기존보다, 속도가 빠릅니다.",
        "(캐나다)",
        "이 필드는 예약어라, 쓸 수 없습니다.",
        "이 값은 키를 지닙니다.",
        "이 작업을 합니다.",
        "보안 업데이트를 제공합니다.",
        "- 아래 표를 참고",
        "- 오류를 경고",
        "- 결과를 보고",
        "- 업그레이드를 권고",
        "체크섬을 확인합니다.",
        "이 기능은 길어지고 짧아질 수 있다.",
        "파일을 엽니다. 경로를 저장합니다.",
        "파일을 연다. 경로를 저장한다.",
        # 자연스러운 문장.
        "파일을 열고 경로를 저장한다.",
        "- 파일을 열고\n경로를 저장한다.",
    ]
    for text in clean:
        got = hard(text)
        assert not got, (text, got)
    for text in clean[:7]:
        assert not lint(text)[0], (text, lint(text)[0])

    assert len(_sentences("예: 파일 e.g. 데이터를 연다. 시작한다.")) == 2
    assert len(_sentences("예: 파일 (e.g. 데이터)를 연다. 다음이다.")) == 2
    assert len(_sentences("기본값은 0. 다음 값은 1.5이다.")) == 2
    assert len(_sentences("**첫 문장이다.** **둘째 문장이다.**")) == 2
    assert count_words(_mask("파일을 `foo bar` 연다 — 지금.")) == 3
    assert count_words(_mask("자세한 내용은 https://example.com/a;b 를 본다.")) == 5
    assert "long-sentence" not in rules(" ".join(["단어"] * 20) + ".", max_words=25)
    assert "long-sentence" in rules(" ".join(["단어"] * 21) + ".", max_words=MAX_WORDS_INSTRUCTION)
    assert not rules("파일이 처리된다.", disabled={"passive-voice"})
    f = lint("문장.\n\n파일 검토를 수행한다.")[0][0]
    assert (f["line"], f["col"]) == (3, 4), f
    t = lint("| 열 | 내용 |\n|---|---|\n| a | 이 기능은 혁신적이다. |")[0]
    assert t and t[0]["line"] == 3 and t[0]["rule"] == "marketing-adjective", t
    # 중첩 목록과 블록 인용 경계
    assert "dangling-conjunction" in rules("- 상위\n    - 하위 항목이고")
    assert "long-sentence" not in rules("**첫째다.** " + " ".join(["단어"] * 13) + ".")
    b = lint("**전:**\n> 짧은 문장.\n\n**후:**\n> 다른 문장.")[0]
    assert not b, b
    # 표 안에서 처음 나온 규칙과 블록 인용 코드 펜스
    assert not hard("> ```text\n> 파일을 연다; 경로를 읽는다.\n> ```")
    # 프런트매터는 실제 YAML key가 있을 때만 무시합니다.
    assert "semicolon" in rules("---\n파일을 연다; 경로를 읽는다.\n---\n")
    assert not rules("---\nname: test\ndescription: x\n---\n파일을 연다.")
    # 다중 줄 HTML 주석
    assert not hard("<!--\n파일을 연다; 경로를 읽는다.\n-->\n파일을 연다.")
    # 목록 항목의 위치와 줄 번호
    e = [x for x in lint("- 항목을 확인 및")[0] if x["rule"] == "dangling-conjunction"][0]
    assert (e["line"], e["col"]) == (1, 10), e
    print("selftest ok")
    return 0


def main(argv):
    parser = argparse.ArgumentParser(
        description="ASD-STE100 원칙을 따르는 한국어 기술 문서 린터(비공식 적응판)",
        allow_abbrev=False)
    parser.add_argument("paths", nargs="*", metavar="FILE")
    parser.add_argument("--json", action="store_true", help="결과를 JSON으로 출력")
    parser.add_argument("--baseline", type=_non_negative_int, default=0, metavar="N",
                        help="위반이 N개를 넘을 때만 실패(기본 0)")
    parser.add_argument("--disable", type=_rule_list, action="append", default=[], metavar="IDS",
                        help="규칙 비활성화, 쉼표로 구분")
    parser.add_argument("--max-words", type=_positive_int, default=MAX_WORDS_DESCRIPTION,
                        metavar="N",
                        help=f"문장당 어절 기준(기본 {MAX_WORDS_DESCRIPTION}, 지시문은 {MAX_WORDS_INSTRUCTION})")
    parser.add_argument("--selftest", action="store_true", help="내장 테스트 실행")
    args = parser.parse_intermixed_args(argv)
    if args.selftest:
        return selftest()
    disabled = set().union(*args.disable) if args.disable else set()
    findings, words = [], 0
    sources = args.paths or ["-"]
    for path in sources:
        try:
            if path == "-":
                text = sys.stdin.read()
            else:
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
        except (OSError, UnicodeDecodeError) as e:
            print(f"오류: {e}", file=sys.stderr)
            return 2
        f, w = lint(text, "<stdin>" if path == "-" else path, args.max_words, disabled)
        findings += f
        words += w
    hard_count = sum(1 for f in findings if f["level"] == HARD)
    report(findings, words, args.json, hard_count, args.baseline)
    return 1 if hard_count > args.baseline else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
