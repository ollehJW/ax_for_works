import unittest
from unittest.mock import patch

from fastapi import HTTPException
from backend.authoring.storage import fragment
from backend.editing.document import Document
from backend.editing.routes import Edit, Replacement, apply_changes, render, save

SOURCE = ('<ac:layout><ac:layout-section ac:type="single"><ac:layout-cell>'
          '<p class="lead">이전 내용</p><table><tbody><tr><td colspan="2"><p>항목</p></td></tr></tbody></table>'
          '<ac:image><ri:attachment ri:filename="사진.png"/></ac:image>'
          '<ac:structured-macro ac:name="code"><ac:plain-text-body><![CDATA[a < b]]></ac:plain-text-body>'
          '</ac:structured-macro></ac:layout-cell></ac:layout-section></ac:layout>')


class PageEditingTests(unittest.TestCase):
    def setUp(self):
        self.doc = Document(SOURCE)
        self.projected = fragment(self.doc.root)
        self.changed = self.projected.replace('이전 내용', '변경 내용')

    def test_round_trip_and_edit(self):
        self.assertEqual(self.doc.restore(self.changed)[0], SOURCE.replace('이전 내용', '변경 내용'))
        self.assertNotIn('사진.png', self.projected)

    def test_reject_lost_object_and_untrusted_markup(self):
        for value in (self.changed.replace('<studio-object', '<p', 1),
                      self.changed + '<script>1</script>', self.changed + '<p onclick="a">a</p>'):
            with self.assertRaises(HTTPException):
                self.doc.restore(value)

    def test_save_current_only(self):
        body = Edit(page_id='42', version=4, title='새 제목', storage=self.changed)
        with patch('backend.editing.routes.fetch_page') as fetch, patch('backend.editing.routes.request') as put, patch('backend.editing.routes.base', return_value='https://example.test'):
            fetch.return_value = {'version': {'number': 5}, 'body': {'storage': {'value': SOURCE}}}
            with self.assertRaises(HTTPException) as caught:
                save(body, 'token')
            self.assertEqual(caught.exception.status_code, 409)
            put.assert_not_called()
            fetch.return_value['version']['number'] = 4
            put.return_value = {'version': {'number': 5}}
            self.assertEqual(save(body, 'token')['version'], 5)
            _, method, path, payload = put.call_args.args
            self.assertEqual((method, path, payload['version']['number']), ('PUT', '/rest/api/content/42', 5))
            self.assertEqual(payload['body']['storage']['value'], SOURCE.replace('이전 내용', '변경 내용'))

    def test_unique_patch(self):
        with self.assertRaises(ValueError):
            apply_changes('aa', [Replacement(before='a', after='b')])
        self.assertEqual(apply_changes('abc', [Replacement(before='bc', after='x')]), 'ax')

    def test_render_marks_text_and_strips_external_content(self):
        def convert(token, method, path, data):
            return {'value': data['value'] + '<script>bad()</script><img src="/download/attachments/42/a.png"/>'}
        with patch('backend.editing.routes.request', side_effect=convert), patch('backend.editing.routes.base', return_value='https://example.test'):
            view = render('token', '42', self.doc, self.projected)
        self.assertIn('data-studio-block=', view)
        self.assertIn('./api/edit/image?', view)
        self.assertNotIn('bad()', view)
