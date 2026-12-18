# asd-ste100-ko — 에이전트 출력을 위한 쉬운 기술 한국어

> **이 저장소는 [github.com/danyuchn/asd-ste100-skill](https://github.com/danyuchn/asd-ste100-skill)의 포크입니다.** 원본 스킬을 한국어 기술 텍스트에 맞게 적응한 한국어판입니다.

[ASD-STE100 Simplified Technical English](https://www.asd-ste100.org/)(STE)의 원칙을 한국어 기술 텍스트에 적용하는 Claude Code 스킬입니다. 길고 모호한 한국어를 짧고 분명한 한국어로 다시 씁니다.

원본은 영어 항공 정비 지시에 쓰던 통제 언어의 규율을 **AI 에이전트**가 읽는 출력에 맞게 바꾼 스킬입니다. 여기서는 같은 규율을 한국어에 맞게 옮겼습니다.

> **ASD-STE100은 영어만 정의합니다.** 공식 한국어 STE 표준은 없습니다. 이 저장소의 한국어 규칙은 ASD-STE100의 원칙을 한국어에 맞게 바꾼 적응이며 ASD 표준이 아닙니다. 인증된 STE 문서가 필요하면 진짜 표준을 사용하십시오.

## 한국어 적응이 다른 점

한국어에는 영어에 없는 모호함의 원인이 있습니다. 이 포트는 영어 규칙을 그대로 번역하지 않고, 한국어에서 다르게 작동하는 부분은 한국어 규칙으로 바꿉니다.

| 영어 규칙 | 한국어 규칙 |
|---|---|
| 단어 20/25개 이하 | 어절 20/25개 이하. 어절은 공백으로 구분한 토큰이며, 한국어는 조사와 어미가 어절에 붙어 정보를 더 많이 담습니다. |
| 명사 덩어리 3단어 이하 | 긴 복합어를 조사와 구로 풉니다. 예: “고압연료펌프입구밸브어셈블리” → “고압 연료 펌프 입구의 밸브 어셈블리”. 린터는 14글자 이상으로 붙여 쓴 한글 복합어를 참고로 표시합니다. |
| 구동사 금지 | 번역투와 우회 동사구를 줄입니다(“~에 있어서”, “~을 통해”, “~로 인해”, “~와 관련하여”). |
| 현재완료 금지 | 한국어에는 현재완료 활용형이 없습니다. “~해 왔다”, “~되어 왔다”는 현재 효력이 핵심일 때만 쓰고, 아니면 현재나 단순 과거로 씁니다. “~했을 수 있다” 같은 양상 표현은 유지합니다. |
| 동사로 쓰기(규칙 3.7) | 명사형과 지원 동사(“분석을 진행한다” → “분석한다”), “~이 가능하다” → “~할 수 있다”, “~할 필요가 있다” → “~해야 한다”로 바꿉니다. 가능성과 의무의 강도는 보존합니다. |
| 피동 제한 | 능동태를 우선하고, “처리되어진다”, “보여진다” 같은 이중 피동을 피합니다. 행위자를 알면 밝히고, 모르면 피동을 유지합니다. |
| 명확한 지시 | “해당”, “상기”, “전술한”, “이것”, “그것” 대신 파일 이름이나 항목 이름을 씁니다. |
| 일관된 어휘 | 한 개념에 한 단어를 씁니다(예: “사용자”와 “유저”를 섞지 않음). 한 문서에는 한 말투만 씁니다(격식체(합니다·하십시오), 해요체, 한다체 중 하나). |
| 헤지 보존 | 가능성·추정 표현(“~할 수 있다”, “가능성이 있다”, “추정된다”, “보인다”, “아마”, “~일 수 있다”)을 절대 지우거나 사실로 바꾸지 않습니다. |

## 전/후 예시

| 전 | 후 |
|---|---|
| 이 도구는 설정된 여러 백엔드 사이에서 상태 동기화를 시도하며, 충돌이 감지되면 설정된 전략에 따라 자동으로 해결할 수 있고, 그렇지 않으면 수동 검토를 위해 충돌을 표시합니다. | 이 도구는 설정된 백엔드 사이에서 상태를 동기화하려고 시도합니다. 충돌을 찾으면 설정된 전략을 읽습니다. 전략이 자동 해결을 허용하면 도구가 사용자 없이 충돌을 해결할 수 있습니다. 도구가 충돌을 해결하지 못하면 수동 검토를 위해 충돌을 보고합니다. |
| 예상 데이터 형식이 일치하지 않아 요청을 처리하는 중에 오류가 발생했을 수 있으며, 오래된 클라이언트 버전이 원인일 수 있습니다. | 요청에 실패했을 수 있습니다. 원인은 서버가 기대하는 데이터 형식과 다른 형식일 수 있습니다. 오래된 클라이언트가 이 불일치를 일으킬 수 있습니다. 클라이언트 버전을 확인하십시오. |

규칙 자체를 설명하는 예시와 실제 사용 사례는 [`examples/before-after.md`](examples/before-after.md)에 더 있습니다.

## 스킬이 하는 일

1. 모드를 고릅니다. **엄격(Strict)** 은 절차서, 오류 메시지, 도구 설명에 씁니다. **STE 문체(STE-flavored)** 는 README, PR 설명, 설명문에 씁니다. STE 문체는 문장 규율은 유지하되 고정 어휘 잠금은 풉니다.
2. 입력 한국어를 읽고 뜻을 파악합니다.
3. 문장별로 모든 규칙 위반을 표시합니다. 모호한 단어, 명사형, 지원 동사, 번역투, 피동과 이중 피동을 확인합니다. 한 문장에 지시가 여러 개인지, 긴 복합어나 생략, 긴 문장이 있는지도 확인합니다. 불명확한 지시어, 말투 혼용, 마케팅 형용사, 세미콜론, 동의어 돌려쓰기도 확인합니다.
4. 표시한 문장을 다시 씁니다. 원문의 사실, 조건, 범위 한정은 하나도 버리지 않습니다. 더 짧게 쓰면 필요한 정확성이 사라지면 더 긴 표현을 유지하고 그 손실을 표시합니다.
5. 다시 쓴 텍스트만 출력합니다. 머리말, 모드 안내, 변경 요약은 붙이지 않습니다. 정확성 때문에 일부러 유지한 구절이 있으면 `유지:` 한 줄만 덧붙입니다.

변경 이유를 요청하면(“변경 내용 보여 줘”, “어떤 규칙을 어겼지”) 규칙 이름을 붙인 전/후 표로 출력합니다.

구조 규칙은 기계적으로 확인할 수 있습니다. 위반한 단어나 문장 부호를 지목할 수 있기 때문입니다. 문맥 판단이 필요한 구조 규칙은 강제하지 않고 참고로 표시합니다. ASD 사전은 린터에 구현하지 않았습니다. 감각이 필요한 규칙은 사용자에게 남겨 둡니다.

린터는 구조 패턴만 확인합니다. 원문과 수정문을 비교하지 않고, 요구 조건의 강도가 유지됐는지 확인하지 않으며, 뜻이 보존됐다고 증명하지 않습니다. 위반이 0개라는 결과는 설정된 구조 검사에서 문제를 찾지 못했다는 뜻일 뿐입니다.

결정적 린터는 세미콜론, 문장 길이, 마케팅 형용사, 명사형, 번역투, 이중 피동, 동의어 돌려쓰기(일부 쌍), 말투 혼용, 지원되는 목록 항목의 끝 접속사를 검사합니다. 피동, “~에 의해” 피동, 불명확한 지시어, 이중 부정, 현재완료적 표현, 긴 복합어, 약어, 의미가 구분되는 동의어 쌍은 참고로 표시합니다. 명사 덩어리의 길이는 형태소 분석이 필요하므로 검사하지 않습니다. 목록에 없는 번역투도 잡지 않습니다. 헤지와 양상은 절대 표시하지 않습니다.

문장 길이 검사에서 단어는 한국어·영문·숫자를 하나 이상 포함한 공백 구분 토큰입니다. 백틱으로 감싼 인라인 코드, 목록 표시, 블록 인용 표시, 띄어 쓴 줄표 같은 문장 부호는 세지 않습니다.

`SKILL.md`, `README.md`, `references/writing-rules.md`는 위반 0개로 통과합니다. 참고 발견은 본문의 피동 표현 등에서 나올 수 있습니다. `python3 scripts/ste-lint-ko.py SKILL.md README.md references/writing-rules.md`로 확인하십시오. 규칙 표의 인용 예시는 언급으로 마스킹하므로 그 안의 금지 패턴은 검사하지 않습니다.

린터는 굽은 인용 부호(“…”, ‘…’), 낫표(「…」, 『…』), «…» 인용 부호, 곧은 큰따옴표 안의 예시를 언급으로 보고 검사하지 않습니다. 블록 인용, 중첩 목록, 표, 코드 펜스, 블록 인용 코드 펜스, 프런트 매터를 처리합니다. HTML 블록과 완전한 CommonMark 문법 전체를 해석하지는 않습니다.

ASD의 공식 약 900단어 승인 사전은 **복제하지 않습니다**. 표준은 무료로 받을 수 있지만 재배포는 무료가 아닙니다. Issue 9는 ASD의 서면 승인이 있거나 여덟 범주의 조직에만 복제를 허용하며, 이 프로젝트는 그 범주에 속하지 않습니다. 이 스킬은 기본 *원칙*(가장 평이한 단어를 고르고 같은 방식으로 씁니다)을 적용하고 고정 단어 목록과 대조하지는 않습니다. 인증된 STE 준수 문서가 필요하면 실제 표준을 사용하십시오.

전체 규칙 요약과 출처는 [`references/writing-rules.md`](references/writing-rules.md)에 있습니다.

## 설치

### 빠른 설치(npx skills)

[skills CLI](https://skills.sh/)로 저장소를 복제하지 않고 설치할 수 있습니다. 프로젝트 루트에서 실행하십시오.

```bash
npx skills add ppzxc/asd-ste100-ko-skill
```

이 명령은 GitHub 저장소에서 스킬을 받아 현재 프로젝트에 설치합니다. CLI는 익명 설치 텔레메트리(스킬 이름과 시각, 개인 정보나 기기 정보 없음)를 skills.sh 순위에 보냅니다. 끄려면 `DISABLE_TELEMETRY=1`을 설정하십시오.

나중에 `npx skills update`로 업데이트할 수 있습니다.

### 복제

```bash
git clone https://github.com/ppzxc/asd-ste100-ko-skill ~/.claude/skills/asd-ste100-ko
```

이 명령은 저장소를 `~/.claude/skills/`에 복제해 모든 Claude Code 프로젝트에서 스킬을 쓸 수 있게 합니다. 기여자나 `git pull`로 최신 상태를 유지하려는 사람에게 적합합니다.

### Claude Code 플러그인

```bash
claude plugin install asd-ste100-ko --marketplace ppzxc/asd-ste100-ko-skill
```

이 명령은 마켓플레이스를 추가하고 `asd-ste100-ko` 스킬을 설치합니다. Claude Code 2.1.292 이상에서 한 번에 설치합니다. 그보다 오래된 버전에서는 `claude plugin marketplace add ppzxc/asd-ste100-ko-skill`을 먼저 실행한 뒤 `claude plugin install asd-ste100-ko@asd-ste100-ko-skill`을 실행하십시오.

## 사용법

한국어 텍스트를 단순하게 하거나 명확하게 해 달라고 요청해 실행합니다.

```text
이 도구 설명을 명확하게 다시 써 줘
이 오류 메시지를 에이전트가 잘못 읽지 않게 고쳐 줘
이 지시에 ASD-STE100 원칙을 적용해 줘
번역투를 없애고 짧게 다시 써 줘
```

또는 텍스트를 붙여 넣고 “이걸 명확하게 해 줘”, “STE100을 적용해 줘”, “이 출력의 모호함을 줄여 줘”라고 말해도 됩니다.

결과로 수정한 텍스트만 받습니다. 어떤 규칙을 적용했는지 보려면 “변경 내용 보여 줘”나 “설명해 줘”를 덧붙이십시오.

## 범위

**적합한 대상:** 에이전트 간 메시지, 도구·함수 설명, 오류 메시지, 시스템 프롬프트, 에이전트 간 지시, 사람이 되물을 수 없는 한국어 텍스트.

**적합하지 않은 대상:** 창작 글, 마케팅 문구, 어조와 뉘앙스가 핵심인 글. STE는 의도적으로 평평하고 직설적입니다.

처음부터 밝혀 둘 한계가 있습니다. 이 스킬은 텍스트의 형식을 고치지 내용을 고치지 않습니다. 할 말이 없는 문단은 짧고 깔끔하지만 여전히 비어 있습니다.

## 린터

`scripts/ste-lint-ko.py`는 구조 규칙을 검사합니다. 파이썬 표준 라이브러리만 사용합니다.

```bash
python3 scripts/ste-lint-ko.py --selftest
python3 scripts/ste-lint-ko.py SKILL.md
printf '%s\n' '파일 검토를 수행한다.' | python3 scripts/ste-lint-ko.py
python3 scripts/ste-lint-ko.py --json --baseline 3 --disable passive-voice FILE
python3 scripts/ste-lint-ko.py --max-words 20 지시문.md   # 지시문 기준
```

위반(advisory-free) 규칙은 기본 0개를 기준으로 실행을 실패시킵니다. 참고(advisory) 발견은 종료 코드를 바꾸지 않습니다. `--disable`로 규칙을 끌 수 있고 `--json`으로 구조화된 결과를 받습니다.

경계 사례는 [`examples/linter-edge-cases.md`](examples/linter-edge-cases.md)에 있습니다. 이 파일은 의도적인 위반 두 개를 만들어 린터를 시험합니다.

## 다른 언어

원본 저장소의 다른 언어 포트입니다. 모두 ASD-STE100이 영어만 정의한다는 점을 밝히고 각 언어에 맞게 적응합니다.

- **독일어:** [paulschell/asd-ste100-german-skill](https://github.com/paulschell/asd-ste100-german-skill)
- **히브리어:** [g4lb/asd-ste100-hebrew-skill](https://github.com/g4lb/asd-ste100-hebrew-skill)
- **인도네시아어:** [jshsinaga/asd-ste100-indonesian-skill](https://github.com/jshsinaga/asd-ste100-indonesian-skill)
- **러시아어:** [erwinete/asd-ste100-ru](https://github.com/erwinete/asd-ste100-ru)
- **베트남어:** [anvyxhq/asd-ste100-multilingual](https://github.com/anvyxhq/asd-ste100-multilingual)

## 관련 도구

- [meiluosi/rewrite-fidelity-skill](https://github.com/meiluosi/rewrite-fidelity-skill) — 원문과 수정문을 비교합니다. 뜻과 양상의 변화를 표시합니다. 패턴 매칭을 쓰므로 표시된 항목은 직접 확인하십시오.

## 출처

- [ASD-STE100 공식 사이트](https://www.asd-ste100.org/)
- [ASD-STE100 — About STE](https://www.asd-ste100.org/about_STE.html)
- [ASD Europe — Simplified Technical English](https://www.asd-europe.org/standards-specifications/simplified-technical-english/)
- [Simplified Technical English — Wikipedia](https://en.wikipedia.org/wiki/Simplified_Technical_English)
- [TechScribe — ASD-STE100 Simplified Technical English](https://www.techscribe.co.uk/techw/asd-simplified-technical-english.htm)
- [원본 스킬 danyuchn/asd-ste100-skill](https://github.com/danyuchn/asd-ste100-skill)

## 라이선스

MIT — [LICENSE](LICENSE) 참고. 원본 저작권은 Dustin Yuchen Teng에게 있습니다.
