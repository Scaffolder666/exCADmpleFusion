"""The AI for hard STEP parts: only with a key, within its money, and the key goes nowhere else."""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "csg_first"))
import ai_program as A  # noqa: E402

ANSWER = {"candidates": [{"content": {"parts": [{"text": "thinking", "thought": True}, {"text": "DONE"}]}, "finishReason": "STOP"}],
          "usageMetadata": {"promptTokenCount": 100000, "candidatesTokenCount": 1000}}


class AiProgramTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        p = mock.patch.object(A, "LEDGER", os.path.join(self.dir.name, "money.json")); p.start(); self.addCleanup(p.stop)

    def server(self):
        s = ThreadingHTTPServer(("127.0.0.1", 0), A.Chat); s.spent, s.waited, s.calls, s.why = 0., 0., 0, None
        threading.Thread(target=s.serve_forever, daemon=True).start(); self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
        return s

    def call(self, s):
        q = json.dumps({"messages": [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]}).encode()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        return json.load(opener.open(urllib.request.Request("http://127.0.0.1:%d/v1/chat/completions" % s.server_port, q)))

    def test_without_a_key_nothing_is_asked(self):
        with mock.patch.object(A, "KEY", ""), mock.patch.object(A, "CLOUD", False), mock.patch.object(A, "write_program") as w:
            with self.assertRaises(A.Refused): A.rebuild(None, self.dir.name)
        w.assert_not_called()

    def test_the_answer_leaves_out_the_thinking_and_counts_the_money(self):
        s = self.server()
        with mock.patch.object(A, "ask", return_value=ANSWER): r = self.call(s)
        self.assertEqual(r["choices"][0]["message"]["content"], "DONE")
        self.assertGreater(s.spent, .07); self.assertAlmostEqual(A.spent_today(), s.spent)

    def test_it_stops_at_the_limit_for_a_part_and_for_a_day(self):
        s = self.server()
        with mock.patch.object(A, "ask", return_value=ANSWER) as ask:
            with mock.patch.object(A, "PART", .05):
                self.call(s)
                with self.assertRaises(urllib.error.HTTPError): self.call(s)
            s.spent = 0.
            with mock.patch.object(A, "DAY", .05), self.assertRaises(urllib.error.HTTPError): self.call(s)
        self.assertEqual(ask.call_count, 1); self.assertEqual(s.why, "money")

    def test_without_a_key_of_its_own_it_asks_the_website_with_a_signed_token(self):
        with mock.patch.object(A, "KEY", ""), mock.patch.object(A.urllib.request, "urlopen") as u:
            u.return_value.read.return_value = b"signed"; url, who = A.where_to_ask()
        self.assertEqual((url, who), (A.SITE, {"Authorization": "Bearer signed"}))
        self.assertIn("audience=" + A.SITE, u.call_args[0][0].full_url)

    def test_yesterdays_money_does_not_count(self):
        json.dump({"day": "2000-01-01", "spent": 99}, open(A.LEDGER, "w"))
        self.assertEqual(A.spent_today(), 0)


if __name__ == "__main__":
    unittest.main()
