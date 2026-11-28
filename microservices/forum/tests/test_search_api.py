import os
import sys
import unittest
from unittest.mock import MagicMock, patch

forum_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, forum_dir)

import app as forum_app


class ForumSearchApiTests(unittest.TestCase):
    def setUp(self):
        self.client = forum_app.app.test_client()

    def test_search_missing_q_returns_400(self):
        res = self.client.get("/forum/messages/search")
        self.assertEqual(res.status_code, 400)
        self.assertIn("error", res.get_json())

    def test_search_empty_q_returns_400(self):
        res = self.client.get("/forum/messages/search?q=   ")
        self.assertEqual(res.status_code, 400)
        self.assertIn("error", res.get_json())

    def test_search_invalid_limit_returns_400(self):
        res = self.client.get("/forum/messages/search?q=test&limit=abc")
        self.assertEqual(res.status_code, 400)
        self.assertIn("error", res.get_json())

    def test_search_limit_out_of_bounds_returns_400(self):
        res = self.client.get("/forum/messages/search?q=test&limit=500")
        self.assertEqual(res.status_code, 400)

    @patch("app.get_es_client")
    def test_search_success_returns_results(self, mock_get_es):
        mock_es = MagicMock()
        mock_get_es.return_value = mock_es
        mock_es.search.return_value = {
            "hits": {
                "hits": [
                    {
                        "_id": "msg-1",
                        "_score": 1.5,
                        "_source": {
                            "id": "msg-1",
                            "chat_id": "chat-123",
                            "author": "Alice",
                            "message": "Hello Sibelius Symphony",
                            "created_at": "2026-11-22T10:00:00+00:00",
                        },
                    }
                ]
            }
        }

        res = self.client.get("/forum/messages/search?q=Symphony&limit=10")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["id"], "msg-1")
        self.assertEqual(data[0]["author"], "Alice")
        self.assertEqual(data[0]["message"], "Hello Sibelius Symphony")
        self.assertEqual(data[0]["score"], 1.5)

    @patch("app.get_es_client")
    def test_search_es_failure_returns_503(self, mock_get_es):
        mock_es = MagicMock()
        mock_get_es.return_value = mock_es
        mock_es.search.side_effect = Exception("Connection refused")

        res = self.client.get("/forum/messages/search?q=test")
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.get_json(), {"error": "search service unavailable"})


if __name__ == "__main__":
    unittest.main()
