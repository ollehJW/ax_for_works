import unittest
from unittest.mock import patch

import httpx
from fastapi import HTTPException

from backend.core import confluence, security
from backend.spaces.routes import PageBranch, page_branch


class CloudTests(unittest.TestCase):
    def test_account_id(self):
        with patch.object(confluence, 'confluence_get') as get:
            get.return_value = httpx.Response(200, json={'type':'known', 'accountId':'cloud', 'displayName':'User'})
            self.assertEqual(confluence.current_profile('test'), ('cloud', 'User'))

    def test_legacy_secret_requires_reconnection(self):
        with patch.object(security, 'cipher') as cipher:
            cipher.return_value.decrypt.return_value = b'legacy'
            with self.assertRaises(HTTPException) as error:
                security.decrypt_token(b'ciphertext')
            self.assertEqual(error.exception.status_code, 409)

    def test_direct_children_without_space_id(self):
        with patch('backend.spaces.routes.database'), patch('backend.spaces.routes.decrypt_token'), \
                patch('backend.spaces.routes.lookup_space', return_value={'id':'17'}), \
                patch('backend.spaces.routes.confluence_get') as get:
            get.side_effect = [httpx.Response(200, json={'spaceId':'17'}),
                               httpx.Response(200, json={'results':[{'type':'page','title':'Hi','id':'44'}],
                                                         '_links':{'next':'/pages?cursor=next%3D'}})]
            data = page_branch(PageBranch(space_key='TEAM', parent_id='42'), 'user')
            self.assertEqual(data['pages'][0]['title'], 'Hi')
            self.assertEqual(data['next_start'], 'next=')
