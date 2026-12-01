import base64
import io
import unittest

from PIL import Image

from backend.authoring.layout import prepare_layout
from backend.authoring.storage import preview_storage, validate_storage


class DraftLayoutTests(unittest.TestCase):
    def test_math_chapters_and_edit(self):
        storage = (r'<h2>A</h2><p><code>latex: \frac{a}{b}</code></p><h3>A1</h3>'
                   r'<h2>B</h2><p><code>latex: \begin{bmatrix}a &amp; b \\ c &amp; d\end{bmatrix}</code></p>')
        prepared, assets = prepare_layout(storage, set())
        names = {image['name'] for image in assets}
        self.assertEqual(len(names), 2)
        self.assertEqual(prepared.count('<p><br/></p>'), 1)
        self.assertIn('<p><br/></p><h2>B', prepared)
        self.assertEqual(prepare_layout(prepared, names), (prepared, []))
        for asset in assets:
            picture = Image.open(io.BytesIO(base64.b64decode(asset['data'])))
            self.assertEqual(picture.format, 'PNG')
            self.assertIsNotNone(picture.getbbox())
            self.assertIn('latex', asset)
        updated, new = prepare_layout(prepared.replace(r'\frac{a}{b}', r'\frac{c}{d}'), names)
        self.assertEqual(len(new), 1)
        self.assertNotIn(new[0]['name'], names)
        self.assertEqual(len(preview_storage(updated, names | {new[0]['name']})[1]), 2)

    def test_native_boxes_and_literal_excel_formula(self):
        macros = ''.join(f'<ac:structured-macro ac:name="{kind}"><ac:parameter ac:name="title">{title}</ac:parameter>'
                         '<ac:rich-text-body><p>문서 안내</p></ac:rich-text-body></ac:structured-macro>'
                         for kind, title in [('panel','결정'),('info','참고'),('tip','가이드'),('warning','주의')])
        storage = macros + '<p><code>=SUM(A1:A5)</code></p>'
        formatted, assets = prepare_layout(storage, set())
        self.assertEqual(assets, [])
        gap = '<p><br/></p>'
        self.assertEqual(formatted.replace(gap, ''), storage)
        self.assertEqual(formatted.count(gap), 4)
        validate_storage(storage)

    def test_block_spacing_is_stable_and_preserves_nested_content(self):
        table = '<table><tbody><tr><td>A</td><td>B</td></tr></tbody></table>'
        items = '<ul><li>첫째</li><li>둘째</li></ul>'
        blocks = ['<p>소개</p>', table, items, '<blockquote>인용</blockquote>', '<h2>2. 결론</h2>']
        gap = '<p><br/></p>'
        storage = '<h2>1. 개요</h2>' + ''.join(blocks) + '<p>결론 본문</p>'
        expected = storage.replace(blocks[-1], gap + blocks[-1])
        self.assertEqual(prepare_layout(storage, set()), (expected, []))
        self.assertEqual(prepare_layout(gap + storage.replace('</p>', '</p>' + gap * 2) + gap, set()), (expected, []))

    def test_one_blank_line_from_object_to_prose(self):
        gap = '<p><br/></p>'
        prose = '<p><strong>결과</strong>를 설명합니다.</p><p>다음 문장입니다.</p>'
        table = '<table><tbody><tr><td>값</td></tr></tbody></table>'
        panel = '<ac:structured-macro ac:name="panel"><ac:rich-text-body><p>안내</p></ac:rich-text-body></ac:structured-macro>'
        image = '<p><ac:image><ri:attachment ri:filename="docx-aaaaaaaaaaaaaaaaaaaaaaaa.png"/></ac:image></p>'
        names = {'docx-aaaaaaaaaaaaaaaaaaaaaaaa.png'}
        for obj in (table, panel, image, '<p><code>=SUM(A1:A5)</code></p>'):
            with self.subTest(obj=obj):
                expected = table + gap + obj + gap + prose + gap + '<h2>결론</h2>'
                for existing in ('', gap, gap * 2):
                    raw = table + obj + existing + prose + '<h2>결론</h2>'
                    self.assertEqual(prepare_layout(raw, names), (expected, []))
                self.assertEqual(prepare_layout(expected, names), (expected, []))

    def test_generated_double_breaks_and_object_boundaries(self):
        gap = '<p><br/></p>'
        panel = '<ac:structured-macro ac:name="info"><ac:rich-text-body><p>안내</p></ac:rich-text-body></ac:structured-macro>'
        table = '<table><tbody><tr><td>항목</td></tr></tbody></table>'
        expected = '<p>첫 줄<br/>다음 줄</p>' + panel + gap + table + gap + panel
        for existing in ('', gap, gap * 2):
            source = '<p>첫 줄<br/><br/>다음 줄</p>' + existing.join([panel, table, panel])
            self.assertEqual(prepare_layout(source, set()), (expected, []))
        self.assertEqual(prepare_layout(expected, set()), (expected, []))
        self.assertEqual(prepare_layout(expected, set(), keep_existing_gaps=True), (expected, []))

    def test_symbol_definitions_follow_equation_without_spacer(self):
        equation = '<p><code>latex: r=D/N</code></p>'
        definitions = '<p>기호 설명: r은 불량률, D는 불량 수량, N은 검사 수량입니다.</p>'
        prepared, assets = prepare_layout(equation + '<p><br/></p>' + definitions, set())
        self.assertIn('</ac:image></p>' + definitions, prepared)
        self.assertEqual(prepare_layout(prepared, {a['name'] for a in assets}), (prepared, []))

    def test_chapter_bold_is_explicit_in_new_storage(self):
        source = '<h2>1. <b>한 눈에</b> <em>보기</em></h2><p>일반 본문</p>'
        expected = '<h2><strong>1. 한 눈에 <em>보기</em></strong></h2><p>일반 본문</p>'
        self.assertEqual(prepare_layout(source, set(), bold_chapters=True)[0], expected)
        self.assertEqual(prepare_layout(expected, set(), bold_chapters=True)[0], expected)
        self.assertEqual(prepare_layout(source, set(), normalize_spacing=False)[0], source)
