"""The Blender service writes a player lesson only for a .blend with Recorder steps."""
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "f3d_replay"))
import server  # noqa: E402


def fake_blender(recorded):
    def run(cmd, **kw):
        out = cmd[-1]
        json.dump({"models": [{"provenance": {"history_limit": "some text", "recorded_step_count": recorded}}]}, open(out, "w"))
        return mock.Mock(stdout="", stderr="", returncode=0)
    return run


class BlendLessonTests(unittest.TestCase):
    def test_a_plain_blend_gets_no_lesson_and_no_error(self):
        with mock.patch.object(server.subprocess, "run", fake_blender(0)), mock.patch.object(server, "_run_lesson", return_value=(None, "")), mock.patch.object(server, "_attach_lesson") as attach:
            server.run_blend(b"BLENDER-v", "enclosure.blend")
        attach.assert_not_called()

    def test_a_recorded_blend_gets_its_lesson(self):
        with mock.patch.object(server.subprocess, "run", fake_blender(12)), mock.patch.object(server, "_run_lesson", return_value=(None, "")), mock.patch.object(server, "_attach_lesson") as attach:
            server.run_blend(b"BLENDER-v", "v8.blend")
        attach.assert_called_once()

    def test_a_long_job_keeps_the_browser_waiting(self):
        import gzip, http.client, threading, time
        def slow(data, name):
            time.sleep(.5)
            if name == "bad.blend":
                raise RuntimeError("not readable")
            return {"models": []}
        with mock.patch.object(server, "KEEP_ALIVE_S", .1), mock.patch.object(server, "run_blend", slow), \
                mock.patch.object(server.Handler, "log_message", lambda *a: None):
            srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                for name, zipped, want in (("ok", True, {"models": []}), ("ok", False, {"models": []}), ("bad", True, {"error": "not readable"})):
                    c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                    began = time.monotonic()
                    c.request("POST", "/blend?name=%s.blend" % name, b"BLENDER-v", {"Accept-Encoding": "gzip"} if zipped else {})
                    r = c.getresponse()
                    self.assertLess(time.monotonic() - began, .4)       # an answer long before the job is done
                    body = r.read()
                    self.assertEqual(json.loads(gzip.decompress(body) if zipped else body), want)
            finally:
                srv.shutdown()
                srv.server_close()

    def test_a_page_that_lost_the_connection_gets_the_same_answer(self):
        import http.client, threading, time, uuid
        runs = []
        def slow(data, name):
            runs.append(name); time.sleep(.6)
            return {"models": [], "run": len(runs)}
        with mock.patch.object(server, "KEEP_ALIVE_S", .1), mock.patch.object(server, "run_blend", slow), \
                mock.patch.object(server.Handler, "log_message", lambda *a: None), mock.patch.object(server.ThreadingHTTPServer, "handle_error", lambda *a: None):
            srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            def ask(method, path, body=None):
                c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10); c.request(method, path, body)
                return c, c.getresponse()
            try:
                job = "/blend?job=%s" % uuid.uuid4()
                self.assertEqual(ask("GET", job)[1].status, 404)
                c, r = ask("POST", job, b"BLENDER-v"); r.close(); c.close()        # lost while it works
                for _ in range(2):          # while it works, and once it is done
                    self.assertEqual(json.loads(ask("GET", job)[1].read())["run"], 1)
                self.assertEqual(json.loads(ask("POST", job, b"BLENDER-v")[1].read())["run"], 1)      # sent again: not worked out again
                self.assertEqual(json.loads(ask("POST", "/blend", b"BLENDER-v")[1].read())["run"], 2)
                with mock.patch.object(server, "KEEP_ANSWER_S", 0):
                    server.start_job(lambda: None)
                self.assertEqual(ask("GET", job)[1].status, 404)
            finally:
                srv.shutdown(); srv.server_close()


if __name__ == "__main__":
    unittest.main()
