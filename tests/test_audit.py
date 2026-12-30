import unittest
from jm_rtl_kit import audit_html, audit_css


class HtmlTests(unittest.TestCase):
    def test_arabic_missing_direction(self):
        f = audit_html('<!doctype html>\n<html lang="ar-IQ">')
        self.assertEqual([(x.rule, x.line) for x in f], [("html-rtl-dir", 2)])

    def test_other_rtl_languages(self):
        for lang in ["fa", "he", "ur", "ckb", "az-Arab"]:
            with self.subTest(lang=lang):
                self.assertEqual(len(audit_html(f'<html lang="{lang}" dir="ltr">')), 1)

    def test_explicit_direction(self):
        for direction in ["rtl", "auto", "RTL"]:
            self.assertEqual(audit_html(f'<html lang="ar" dir="{direction}">'), [])

    def test_invalid(self):
        self.assertEqual(audit_html('<html dir="nonsense">')[0].rule, "html-invalid-dir")
        self.assertEqual(audit_html('<html dir>')[0].rule, "html-invalid-dir")

    def test_duplicate_root_attributes_keep_first_occurrence(self):
        cases = [
            ('<html lang=ar dir=ltr DIR=rtl>', ["html-rtl-dir"]),
            ('<html lang=en LANG=ar>', []),
            ('<html LANG=ar lang=en>', ["html-rtl-dir"]),
            ('<html dir=rtl DIR=bad>', []),
            ('<html dir=bad DIR=rtl>', ["html-invalid-dir"]),
            ('<html lang=ar dir DIR=rtl>', ["html-invalid-dir"]),
            ('<html lang=ar dir="" DIR=rtl>', ["html-invalid-dir"]),
        ]
        for markup, expected in cases:
            with self.subTest(markup=markup):
                self.assertEqual([f.rule for f in audit_html(markup)], expected)

    def test_latin_script(self):
        self.assertEqual(audit_html('<html lang="ar-Latn">'), [])
        self.assertEqual(audit_html('<html lang="en">'), [])
        self.assertEqual(len(audit_html('<html lang="ar-x-Latn">')), 1)

    def test_fragment_comment_and_script(self):
        self.assertEqual(audit_html('<p lang="ar">x</p>'), [])
        self.assertEqual(audit_html('<!-- <html lang="ar"> --><script>const x="<html lang=ar>"</script>'), [])

    def test_style_findings_keep_document_lines_and_root_check(self):
        source = ('<html lang="ar">\n<style\n media="screen">.card {\n'
                  '  margin-left: 1rem;\n  text-align: right;\n}</style>\n</html>')
        findings = audit_html(source)
        self.assertEqual([(f.rule, f.line) for f in findings], [
            ("html-rtl-dir", 1),
            ("css-physical-property", 4),
            ("css-physical-value", 5),
        ])
        self.assertIn("margin-inline-start", findings[1].suggestion)
        self.assertIn("text-align: end", findings[2].suggestion)

    def test_multiple_style_blocks_in_a_fragment(self):
        source = ('<style>.one { right: 0 }</style>\n'
                  '<p>Example</p>\n'
                  '<STYLE>\n.two { /* left: 1px */ float: left }\n</STYLE>')
        self.assertEqual([(f.rule, f.line) for f in audit_html(source)], [
            ("css-physical-property", 1), ("css-physical-value", 4),
        ])

    def test_only_real_style_blocks_are_audited(self):
        source = ('<!-- <style>a { left: 0 }</style> -->\n'
                  '<script>const s = "<style>a { right: 0 }</style>";</script>\n'
                  '<p style="margin-left: 1px">Example</p>\n'
                  '<style>a { padding-right: 1rem }</style>')
        self.assertEqual([(f.rule, f.line) for f in audit_html(source)], [
            ("css-physical-property", 4),
        ])

    def test_style_type_selects_css_only(self):
        for attribute in ('', ' type', ' type=""', ' type="text/css"', ' TYPE="Text/CsS"'):
            with self.subTest(attribute=attribute):
                findings = audit_html(f'<style{attribute}>.x {{ left: 0 }}</style>')
                self.assertEqual([(f.rule, f.line) for f in findings], [("css-physical-property", 1)])

        for value in ("text/plain", "text/css; charset=utf-8", "text/cſs"):
            with self.subTest(value=value):
                source = (f'<style type="{value}">.x {{ left: 0 }}</style>\n'
                          '<style>.y { float: right }</style>')
                self.assertEqual([(f.rule, f.line) for f in audit_html(source)], [("css-physical-value", 2)])

    def test_style_with_logical_css(self):
        for direction in ("rtl", "ltr"):
            with self.subTest(direction=direction):
                self.assertEqual(audit_html(
                    f'<html dir="{direction}"><style>a {{ margin-inline-start: 1em; '
                    'text-align: end }</style></html>'), [])


class CssTests(unittest.TestCase):
    def test_properties_and_lines(self):
        findings = audit_css('a {\n margin-left: 1rem;\n padding-right: 1rem;\n border-top-right-radius: 4px }')
        self.assertEqual([f.line for f in findings], [2, 3, 4])
        self.assertIn("margin-inline-start", findings[0].suggestion)
        self.assertIn("border-start-end-radius", findings[2].suggestion)

    def test_values(self):
        findings = audit_css('a {text-align: LEFT !important; float:right; clear:left}')
        self.assertEqual([f.rule for f in findings], ["css-physical-value"] * 3)
        self.assertIn("float: inline-end", findings[1].suggestion)

    def test_logical_properties(self):
        self.assertEqual(audit_css('a {margin-inline-start: 0; text-align: start; inset-inline-end: 0}'), [])

    def test_comments_and_strings(self):
        css = 'a { /* margin-left: 5px; */ content: "left:0; right:0}"; text-align: "left"; margin-right:1px}'
        self.assertEqual(len(audit_css(css)), 1)

    def test_nested_at_rule_and_values_with_delimiters(self):
        css = '@media (width > 500px) { a { background: url("x;{}.png"); margin-left: calc(2px + 1%); } }'
        self.assertEqual(len(audit_css(css)), 1)

    def test_supports_and_pseudo_selectors(self):
        css = '@supports (left: 0) { a { left:hover {color:red;} inset-inline-start: 0; } }'
        self.assertEqual(audit_css(css), [])

    def test_case_and_comment_spacing(self):
        findings = audit_css('a {\n /* note */\n MARGIN-LEFT /* c */ : 0; }')
        self.assertEqual(findings[0].line, 3)

    def test_escaped_delimiters(self):
        self.assertEqual(len(audit_css(r'a { content: "escaped \"; left:1"; right: 0; }')), 1)

    def test_separate_files(self):
        self.assertEqual(audit_css('left:1; right:2'), [])
        self.assertEqual(audit_css('/* no closing comment'), [])


if __name__ == "__main__":
    unittest.main()
