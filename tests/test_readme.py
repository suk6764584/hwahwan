"""설명서에 적은 파일과 줄 번호가 실제 코드와 맞는지 본다. 코드를 고쳐 줄이 밀렸으면 python tests/test_readme.py --fix 로 맞춘다."""

import re, sys, unicodedata, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
# [`site/build.py:357`](site/build.py#L357) `shop_page` 처럼 적은 것
REF = re.compile(r"\[`([\w./-]+):(\d+)`\]\(([\w./-]+)#L(\d+)\) `(\w+)`")


def lines_of(path, name):
    """그 파일에서 name 을 만드는 줄들. 파이썬의 def 와 class, 자바스크립트의 function 과 const."""
    made = re.compile(rf"^\s*(?:async )?(?:def|class|function|const|let) {re.escape(name)}\b")
    return [n for n, line in enumerate((ROOT / path).read_text(encoding="utf-8").splitlines(), 1) if made.match(line)]


class Readme(unittest.TestCase):
    def test_lines_are_where_the_readme_says(self):
        found = REF.findall(README.read_text(encoding="utf-8"))
        self.assertGreater(len(found), 15)
        for path, shown, target, line, name in found:
            self.assertEqual((path, shown), (target, line))
            self.assertIn(int(line), lines_of(path, name), f"{path} 의 {name}")

    def test_styles_are_copied_as_they_are(self):
        """설명서에 옮긴 모양 규칙은 first.css 와 style.css 에 있는 줄과 같아야 한다."""
        real = re.sub(r"\s+", " ", "".join((ROOT / "site/static" / n).read_text(encoding="utf-8") for n in ("first.css", "style.css")))
        shown = [d for block in re.findall(r"```css\n(.*?)```", README.read_text(encoding="utf-8"), re.S) for d in re.findall(r"[\w-]+: [^;{}]+;", re.sub(r"/\*.*?\*/", "", block))]
        self.assertGreater(len(shown), 15)
        self.assertEqual([d for d in shown if d not in real], [])

    def test_code_is_copied_as_it_is(self):
        """설명서에 옮긴 파이썬과 HTML 은 첫 줄에 적은 파일에 한 글자도 다르지 않게 있어야 한다(함수의 설명 글만 뺀다)."""
        found = re.findall(r"```(?:python|html)\n(?:# |<!-- )([\w./]+)(?: -->)?\n(.*?)```", README.read_text(encoding="utf-8"), re.S)
        self.assertEqual([name for name, _ in found], ["site/heads.py", "site/templates/base.html"])
        for name, shown in found:
            real = re.sub(r'\n    """.*?"""(?=\n)', "", (ROOT / name).read_text(encoding="utf-8"), flags=re.S)
            lines = [line for line in shown.splitlines() if line]
            for a, b in zip(lines, lines[1:]):
                self.assertIn(a + "\n" if name.endswith(".html") else f"{a}\n{b}\n", real, name)

    def test_looks_right_on_github(self):
        """한 문단에 ~ 가 둘이면 깃허브가 그 사이에 취소선을 긋는다. 코드 줄이 길면 오른쪽이 잘린다(한글은 두 칸)."""
        text = README.read_text(encoding="utf-8")
        for part in re.sub(r"```.*?```|`[^`\n]*`|\([^()\s]*\)", "", text, flags=re.S).split("\n"):
            self.assertLess(part.count("~"), 2, part[:80])
        for block in re.findall(r"```\w+\n(.*?)```", text, re.S):
            for line in block.splitlines():
                self.assertLessEqual(sum(1 + (unicodedata.east_asian_width(c) in "WF") for c in line), 114, line)

    def test_files_and_pictures_exist(self):
        for link in re.findall(r"\]\(((?!https?:|\.\./)[^)#]+)", README.read_text(encoding="utf-8")):
            self.assertTrue((ROOT / link).exists(), link)


if __name__ == "__main__":
    if "--fix" in sys.argv:

        def right(m):
            path, name = m[1], m[5]
            at = lines_of(path, name)
            if not at:
                raise SystemExit(f"{path} 에 {name} 이 없다")
            n = min(at, key=lambda x: abs(x - int(m[2])))
            return f"[`{path}:{n}`]({path}#L{n}) `{name}`"

        README.write_text(REF.sub(right, README.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
        print("줄 번호를 맞췄다")
    else:
        unittest.main()
