import unittest
from unittest.mock import MagicMock

import sync_worker


class CDCSyncTests(unittest.TestCase):
    def test_format_created_at(self):
        # Epoch millis
        ts_ms = 1700000000000
        formatted = sync_worker.format_created_at(ts_ms)
        self.assertTrue("2023" in formatted or "202" in formatted)

        # ISO string
        iso_str = "2026-11-22T10:00:00Z"
        self.assertEqual(sync_worker.format_created_at(iso_str), iso_str)

    def test_process_cdc_create_event(self):
        mock_es = MagicMock()
        event = {
            "payload": {
                "op": "c",
                "after": {
                    "message_id": "uuid-1234",
                    "chat_id": "chat-5678",
                    "author": "Sibelius",
                    "message": "Finlandia",
                    "created_at": 1700000000000,
                },
            }
        }

        sync_worker.process_cdc_event(mock_es, event)
        mock_es.index.assert_called_once()
        call_kwargs = mock_es.index.call_args[1]
        self.assertEqual(call_kwargs["index"], "forum_messages")
        self.assertEqual(call_kwargs["id"], "uuid-1234")
        self.assertEqual(call_kwargs["document"]["author"], "Sibelius")
        self.assertEqual(call_kwargs["document"]["message"], "Finlandia")

    def test_process_cdc_delete_event(self):
        mock_es = MagicMock()
        event = {
            "payload": {
                "op": "d",
                "before": {
                    "message_id": "uuid-1234",
                },
            }
        }

        sync_worker.process_cdc_event(mock_es, event)
        mock_es.delete.assert_called_once_with(index="forum_messages", id="uuid-1234")


if __name__ == "__main__":
    unittest.main()
