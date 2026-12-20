import os
import unittest
from unittest.mock import Mock, patch

import twitter_monitor as monitor


class MonitorTest(unittest.TestCase):
    def setUp(self):
        for p in (patch.dict(os.environ, {}, clear=True), patch.object(monitor, "DataManager"),
                  patch.object(monitor.signal, "signal"), patch.object(monitor.time, "sleep")):
            p.start()
            self.addCleanup(p.stop)
        get = patch.object(monitor.requests.Session, "get")
        self.get = get.start()
        self.get.return_value.json.return_value = {}
        self.addCleanup(get.stop)

    def test_blipbird_cursor_and_deduplication(self):
        os.environ["AISIGHTS_BLIPBIRD_KEY"] = " new "
        with patch.object(monitor, "TWITTER_API_KEY", "old"):
            client = monitor.TwitterMonitor()
        self.assertEqual(client.session.headers["X-API-Key"], "new")
        self.get.side_effect = [Mock(status_code=200, json=Mock(return_value={
            "tweets": [{"id": t} for t in ids], "has_next_page": True, "next_cursor": "more"
        })) for ids in (["1"], ["1", "2"])]
        self.assertEqual(len(client.get_tweets_advanced_search(["a", "b"])), 2)
        self.assertEqual(self.get.call_count, 2)
        first, second = self.get.call_args_list
        self.assertEqual(first.args[0], "https://api.blipbird.com/twitter/tweet/advanced_search")
        self.assertIn("from:a OR from:b", first.kwargs["params"]["query"])
        self.assertEqual(second.kwargs["params"]["cursor"], "more")
        self.assertFalse(first.kwargs["allow_redirects"])

    def test_legacy_selection_and_redirect(self):
        with patch.object(monitor, "TWITTER_API_KEY", "old"):
            client = monitor.TwitterMonitor()
        self.assertEqual(client.session.headers["X-API-Key"], "old")
        self.get.return_value.status_code = 302
        self.assertEqual(client.get_tweets_advanced_search(["a"]), [])
        self.assertTrue(self.get.call_args.args[0].startswith("https://api.twitterapi.io/"))
        self.get.return_value.json.assert_not_called()

    def test_placeholder_does_not_send_requests(self):
        with patch.object(monitor, "TWITTER_API_KEY", "#"):
            self.assertEqual(monitor.TwitterMonitor().get_tweets_advanced_search(["a"]), [])
        self.get.assert_not_called()
