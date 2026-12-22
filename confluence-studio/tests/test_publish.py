import base64
import os
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import httpx
from fastapi import HTTPException

from backend.authoring.publish import Publication, publish


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.name = 'pdf-' + 'a' * 24 + '.png'
        self.body = Publication(title=' 새 글 ', space_key='TEAM', parent_id='42',
                                storage=f'<p><ac:image><ri:attachment ri:filename="{self.name}"/></ac:image></p>',
                                images=[{'name': self.name, 'data': base64.b64encode(b'\x89PNG\r\n\x1a\n').decode()}])
        self.enterContext(patch.dict(os.environ, CONFLUENCE_BASE_URL='https://example.atlassian.net/wiki',
                                    CONFLUENCE_CLOUD_ID='11111111-1111-4111-8111-111111111111'))
        self.enterContext(patch('backend.authoring.publish.database'))
        self.enterContext(patch('backend.authoring.publish.decrypt_token', return_value='test'))
        self.get = self.enterContext(patch('backend.authoring.publish.confluence_get'))
        self.enterContext(patch('backend.authoring.publish.lookup_space', return_value={'id': '17'}))
        self.parent = httpx.Response(200, json={'spaceId': '17'})
        self.empty = httpx.Response(200, json={'results': []})
        self.duplicate = httpx.Response(200, json={'results': [{'id': '20'}]})
        self.get.side_effect = [self.parent, self.empty]
        client = self.enterContext(patch('backend.authoring.publish.httpx.Client'))
        self.post = client.return_value.__enter__.return_value.post
        self.post.return_value.json.return_value = {'id': '73'}

    def test_page_and_attachment(self):
        result = publish(self.body, 'test')
        self.assertEqual(result, {'url': 'https://example.atlassian.net/wiki/pages/viewpage.action?pageId=73'})
        create, upload = self.post.call_args_list
        self.assertEqual(create.kwargs['json']['parentId'], '42')
        self.assertEqual(create.kwargs['json']['title'], '새 글')
        self.assertEqual(create.kwargs['json']['body']['value'], self.body.storage)
        self.assertEqual(upload.kwargs['files'][0][1][0], self.name)

    def test_duplicate_blocks_creation(self):
        self.get.side_effect = [self.parent, self.duplicate]
        self.body.title = ' 가 & 나? '
        with self.assertRaises(HTTPException) as caught:
            publish(self.body, 'test')
        query = parse_qs(urlsplit(self.get.call_args.args[1]).query)
        self.assertEqual(query['title'], ['가 & 나?'])
        self.assertEqual(query['space-id'], ['17'])
        self.assertEqual(caught.exception.detail['code'], 'duplicate_title')
        self.post.assert_not_called()

    def test_conflicting_create_rechecks_title(self):
        self.get.side_effect = [self.parent, self.empty, self.duplicate]
        self.post.return_value = httpx.Response(400)
        with self.assertRaises(HTTPException) as caught:
            publish(self.body, 'test')
        self.assertEqual(caught.exception.detail['code'], 'duplicate_title')
        self.post.assert_called_once()

    def test_failed_lookup_blocks_creation(self):
        self.get.side_effect = [self.parent, httpx.Response(503)]
        with self.assertRaises(HTTPException) as caught:
            publish(self.body, 'test')
        self.assertEqual(caught.exception.status_code, 502)
        self.post.assert_not_called()

    def test_missing_asset_prevents_creation(self):
        self.body.images.clear()
        with self.assertRaises(HTTPException):
            publish(self.body, 'test')
        self.post.assert_not_called()

    def test_attachment_failure_returns_created_page(self):
        self.post.side_effect = [self.post.return_value, httpx.ReadTimeout('timeout')]
        result = publish(self.body, 'test')
        self.assertIn('warning', result)
        self.assertIn('pageId=73', result['url'])
