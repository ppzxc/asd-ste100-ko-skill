import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "ste-lint-ko.py"


def run_lint(*args, stdin=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        input=stdin,
        text=True,
        encoding="utf-8",
        capture_output=True,
        cwd=ROOT,
    )


def lint_json(text, *args):
    result = run_lint("--json", *args, stdin=text)
    data = json.loads(result.stdout)
    return result.returncode, data


class CliTests(unittest.TestCase):
    def test_clean_text_exits_zero(self):
        result = run_lint(stdin="파일을 연다.\n")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("0개 발견", result.stdout)

    def test_hard_violation_exits_one_and_baseline_passes(self):
        result = run_lint(stdin="파일 검토를 수행한다.\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("nominalization", result.stdout)
        baseline = run_lint("--baseline", "1", stdin="파일 검토를 수행한다.\n")
        self.assertEqual(baseline.returncode, 0)

    def test_disable_rule_removes_hard_finding(self):
        result = run_lint("--disable", "nominalization", stdin="파일 검토를 수행한다.\n")
        self.assertEqual(result.returncode, 0)
        self.assertIn("0개 발견", result.stdout)

    def test_json_output_contract(self):
        rc, data = lint_json("파일 검토를 수행한다. 매끄러운 도구다.")
        self.assertEqual(rc, 1)
        self.assertEqual(data["hard_count"], 2)
        self.assertEqual(data["count"], 2)
        self.assertEqual({v["rule"] for v in data["violations"]},
                         {"nominalization", "marketing-adjective"})
        for key in ("file", "line", "col", "rule", "level", "message", "match"):
            self.assertIn(key, data["violations"][0])

    def test_intermixed_arguments_and_abbreviation_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            clean = Path(tmp) / "clean.md"
            bad = Path(tmp) / "bad.md"
            clean.write_text("파일을 연다.\n", encoding="utf-8")
            bad.write_text("파일 검토를 수행한다.\n", encoding="utf-8")
            result = run_lint(str(clean), "--json", str(bad))
            self.assertEqual(result.returncode, 1, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["hard_count"], 1)
            self.assertEqual(data["violations"][0]["file"], str(bad))
            abbreviated = run_lint("--b", "0", str(clean))
            self.assertEqual(abbreviated.returncode, 2)

    def test_invalid_cli_values_exit_two(self):
        self.assertEqual(run_lint("--max-words", "0", stdin="파일을 연다.\n").returncode, 2)
        self.assertEqual(run_lint("--disable", "unknown-rule", stdin="파일을 연다.\n").returncode, 2)

    def test_unreadable_and_invalid_utf8_exit_two(self):
        missing = run_lint("/tmp/definitely-missing-ste-lint-file.md")
        self.assertEqual(missing.returncode, 2)
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.md"
            bad.write_bytes(b"\xff\xfe\x00\x81")
            result = run_lint(str(bad))
            self.assertEqual(result.returncode, 2)
            self.assertIn("오류:", result.stderr)


class ParserAndRuleTests(unittest.TestCase):
    def assert_clean(self, text):
        rc, data = lint_json(text)
        self.assertEqual(rc, 0, data)
        self.assertEqual(data["hard_count"], 0, data)

    def test_markdown_parser_boundaries(self):
        self.assert_clean("> ```text\n> 파일을 연다; 경로를 읽는다.\n> ```")
        self.assert_clean("**전:**\n> " + " ".join(["단어"] * 25) + ".")
        self.assert_clean("``검토를 수행한다 ` 매끄러운`` 코드")
        self.assert_clean('이 문장은 "파일을 삭제한다."로 고칩니다.')
        self.assert_clean("- 파일을 열고\n경로를 저장한다.")
        self.assert_clean("| AWS 람다 | 함수를 실행합니다. |")
        self.assert_clean("값은 &amp; 기호로 구분한다.")
        self.assert_clean("<!--\n파일을 연다; 경로를 읽는다.\n-->\n파일을 연다.")
        self.assert_clean("「검토를 수행한다; 매끄러운」이라고 쓰지 않는다.")
        rc, data = lint_json("```text\n```not-a-close\n```\n파일을 연다; 경로를 읽는다.")
        self.assertEqual(rc, 1)
        self.assertIn("semicolon", {v["rule"] for v in data["violations"] if v["level"] == "advisory-free"})
        rc, data = lint_json("```a```를 실행한다. `검토를 수행한다; 매끄러운`")
        self.assertEqual(rc, 0, data)

    def test_false_positive_regressions(self):
        self.assert_clean("원인으로 추정된다.")
        self.assert_clean("파일이 이 폴더에 있어서 바로 읽습니다.")
        self.assert_clean("데이터가 캐시에 있어 응답이 빠릅니다.")
        self.assert_clean("요청마다, 토큰을 검사합니다.")
        self.assert_clean("기존보다, 속도가 빠릅니다.")
        self.assert_clean("(캐나다)")
        self.assert_clean("이 필드는 예약어라, 쓸 수 없습니다.")
        self.assert_clean("이 값은 키를 지닙니다.")
        self.assert_clean("이 작업을 합니다.")
        self.assert_clean("보안 업데이트를 제공합니다.")
        self.assert_clean("이 작업이 가능합니다.")
        self.assert_clean("이 작업을 할 수 있습니다.")
        self.assert_clean("확인하는 것이 바람직합니다.")
        for item in ("- 아래 표를 참고", "- 오류를 경고", "- 결과를 보고", "- 업그레이드를 권고"):
            self.assert_clean(item)
        self.assert_clean("체크섬을 확인합니다.")
        self.assert_clean("체크박스를 확인합니다.")
        self.assert_clean("체크리스트를 확인합니다.")
        self.assert_clean("이 기능은 길어지고 짧아질 수 있습니다.")
        self.assert_clean("이 값은 의미를 가집니다.")

    def test_hard_rule_recoveries(self):
        cases = [
            ("파일이 삭제됩니다.", "passive-voice", "advisory"),
            ("파일이 처리되어진다.", "double-passive", "advisory-free"),
            ("결과가 보여집니다.", "double-passive", "advisory-free"),
            ("이 도구는 매끄럽게 연결된다.", "marketing-adjective", "advisory-free"),
            ("이 기능은 손쉽게 설정된다.", "marketing-adjective", "advisory-free"),
            ("이 기능은 뛰어난 성능을 낸다.", "marketing-adjective", "advisory-free"),
            ("seamless하게 연결된다.", "marketing-adjective", "advisory-free"),
            ("우리는 본사에서 기술 보고서를 받아 왔다.", "continuative-perfect", "advisory"),
            ("파일을 엽니다. 결과가 표시돼요.", "mixed-style", "advisory-free"),
            ("- 파일이 열리고", "dangling-conjunction", "advisory-free"),
            ("- 서버에 연결하고", "dangling-conjunction", "advisory-free"),
            ("- 값을 다시 확인하고", "dangling-conjunction", "advisory-free"),
            ("파일이 서버에 의한 것이다.", "passive-agent", "advisory"),
            ("파일을 읽지 않으면 안 된다.", "double-negation", "advisory"),
        ]
        for text, rule, level in cases:
            rc, data = lint_json(text)
            found = [v for v in data["violations"] if v["rule"] == rule]
            self.assertTrue(found, (text, rule, data))
            self.assertIn(level, {v["level"] for v in found}, (text, rule, data))
            if level == "advisory-free":
                self.assertEqual(rc, 1, (text, rule, data))

    def test_edge_case_fixture_expected_findings(self):
        result = run_lint("--json", "examples/linter-edge-cases.md")
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        hard = [(v["line"], v["rule"]) for v in data["violations"] if v["level"] == "advisory-free"]
        self.assertEqual(hard, [(7, "dangling-conjunction"), (8, "dangling-conjunction")])


def lint_summary(text):
    rc, data = lint_json(text)
    return {
        "words": data["words"],
        "exit_code": rc,
        "hard_count": data["hard_count"],
        "count": data["count"],
        "violations": [
            {key: v[key] for key in ("level", "rule", "line", "col", "match")}
            for v in data["violations"]
        ],
    }


def blockquote_after(lines, label):
    start = lines.index(label) + 1
    block = []
    while start < len(lines) and lines[start].startswith(">"):
        block.append(lines[start][1:].strip())
        start += 1
    return " ".join(block).strip()


class ExampleDocumentTests(unittest.TestCase):
    def setUp(self):
        self.document = (ROOT / "examples" / "before-after.md").read_text(encoding="utf-8")
        self.lines = self.document.splitlines()

    def test_part1_table_matches_linter(self):
        start = self.lines.index("## 1부 — 규칙별 검증 예시")
        end = self.lines.index("## 2부 — 에이전트 출력에 적용")
        rows = []
        for line in self.lines[start:end]:
            if not line.startswith("| ") or line.startswith("| 규칙 ") or line.startswith("|---"):
                continue
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) == 4:
                rows.append(cells)
        self.assertEqual(len(rows), 9, rows)
        for label, rule_id, before_cell, after_cell in rows:
            rule = rule_id.strip("`")
            before = before_cell.strip("“”")
            after = after_cell.strip("“”")
            before_rc, before_data = lint_json(before)
            hard_rules = [v["rule"] for v in before_data["violations"]
                          if v["level"] == "advisory-free"]
            self.assertIn(rule, hard_rules, (label, before, before_data))
            self.assertEqual(before_rc, 1, (label, before_data))
            after_rc, after_data = lint_json(after)
            self.assertEqual(after_rc, 0, (label, after_data))
            self.assertEqual(after_data["count"], 0, (label, after_data))

    def test_part2_measurements_match_linter(self):
        sections = re.split(r"(?m)^### 예시 [A-D] — .+$", self.document)[1:]
        self.assertEqual(len(sections), 4)
        for section in sections:
            lines = section.splitlines()
            before = blockquote_after(lines, "**전:**")
            after = blockquote_after(lines, "**후:**")
            blocks = dict(re.findall(
                r"\*\*(전|후) 린터 실측:\*\*\s*```json\s*(\{.*?\})\s*```",
                section, flags=re.S))
            self.assertEqual(set(blocks), {"전", "후"}, section[:200])
            self.assertEqual(json.loads(blocks["전"]), lint_summary(before))
            self.assertEqual(json.loads(blocks["후"]), lint_summary(after))
            self.assertEqual(json.loads(blocks["후"])["count"], 0)


if __name__ == "__main__":
    unittest.main()
