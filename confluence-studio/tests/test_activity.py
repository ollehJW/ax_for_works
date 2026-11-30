import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from backend.core.activity import ActivityMiddleware, VIEW_AREAS


class ActivityTests(unittest.TestCase):
    def activity(self, path, view=None):
        async def endpoint(scope, receive, send):
            event = scope['state']['activity']
            event['user'] = 'test-user'
            if view:
                event.update(action=VIEW_AREAS[view], kind='방문')
            await send({'type':'http.response.start','status':200})
            await send({'type':'http.response.body','body':b'{}'})

        with patch('backend.core.activity.write') as write:
            asyncio.run(ActivityMiddleware(endpoint)({'type':'http','method':'POST','path':path},None,AsyncMock()))
        return write

    def test_work_and_visits_have_readable_area_and_korean_time(self):
        args = self.activity('/api/draft/revise').call_args.args[1]
        self.assertEqual(args[2:4], ('페이지 작성','작업'))
        self.assertEqual(args[4].utcoffset().total_seconds(), 9*3600)
        visit = self.activity('/api/activity/view','history').call_args.args[1]
        self.assertEqual(visit[2:4], ('작업 기록','방문'))

    def test_background_requests_do_not_inflate_activity(self):
        for path in ('/api/pages','/api/draft/preview','/api/draft/history/save','/api/draft/history/list'):
            with self.subTest(path=path):
                self.activity(path).assert_not_called()
