import http.cookiejar
import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPCookieProcessor
from http.server import ThreadingHTTPServer
from server import Handler, SESSIONS


class QuietHandler(Handler):
    def log_message(self, *_args): pass


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1",0),QuietHandler)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join()

    def setUp(self):
        SESSIONS.clear()
        self.client = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def request(self,path,data=None,client=None,origin=None):
        headers = {"Content-Type":"application/json"}
        if origin: headers["Origin"] = origin
        req = Request(self.base+path, data=json.dumps(data).encode() if data is not None else None, headers=headers)
        try:
            with (client or self.client).open(req) as res:
                return res.status,json.load(res)
        except HTTPError as exc:
            return exc.code,json.load(exc)

    def test_static_and_initial_state(self):
        with self.client.open(self.base) as res:
            self.assertIn("Poker Room",res.read().decode())
            self.assertIn("script-src 'self'",res.headers["Content-Security-Policy"])
        self.assertEqual(self.request('/api/state'),(200,{"game":None}))

    def test_http_game_and_revision_validation(self):
        status,result = self.request('/api/new',{"seats":6}); self.assertEqual(status,200)
        self.assertTrue(result["frames"])
        self.assertEqual(result["frames"][-1],result["game"])
        self.assertEqual(len(result["frames"][0]["history"]),2)
        game = result["game"]
        first_payload = None
        for _ in range(80):
            if game["done"]: break
            self.assertTrue(all(not p["hole"] for p in game["players"][1:]))
            payload = {"hand_number":game["hand_number"],"revision":game["revision"],
                       "action":"check" if game["legal"]["can_check"] else "call"}
            if first_payload is None: first_payload = payload.copy()
            status,result = self.request('/api/action',payload); self.assertEqual(status,200,result)
            frames = result["frames"]
            self.assertEqual(frames[-1],result["game"])
            self.assertEqual(len(frames[0]["history"]),game["revision"] + 1)
            for previous,following in zip(frames,frames[1:]):
                self.assertEqual(len(following["history"]),len(previous["history"]) + 1)
            for frame in frames:
                if not frame["done"]:
                    self.assertTrue(all(not p["hole"] for p in frame["players"][1:]))
                    self.assertTrue(all("decision" not in h for h in frame["history"]))
            game = result["game"]
        self.assertTrue(game["done"])
        self.assertTrue(all(len(p["hole"]) == 2 for p in game["players"]))
        self.assertTrue(any("decision" in h for h in game["history"]))
        status,_ = self.request('/api/action',first_payload); self.assertEqual(status,400)
        status,result = self.request('/api/next',{"hand_number":game["hand_number"],"revision":game["revision"]})
        self.assertEqual(status,200); self.assertEqual(result["game"]["hand_number"],2)

    def test_sessions_are_separate(self):
        self.request('/api/new',{"seats":2})
        other = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.assertEqual(self.request('/api/state',client=other),(200,{"game":None}))

    def test_reject_external_origin_and_invalid_seats(self):
        self.assertEqual(self.request('/api/new',{"seats":6},origin='http://example.com')[0],403)
        self.assertEqual(self.request('/api/new',{"seats":3})[0],400)
        self.assertEqual(self.request('/api/new',{"seats":True})[0],400)
        self.assertEqual(self.request('/missing',{})[0],404)


    def test_postflop_mode_and_switch_back(self):
        status,result = self.request('/api/new',{"seats":6,"practice_mode":"postflop"})
        self.assertEqual(status,200,result)
        first = result["frames"][0]
        self.assertEqual(first["street"],"フロップ")
        self.assertEqual(first["practice_mode"],"postflop")
        self.assertTrue(all(not p["hole"] for p in first["players"][1:]))
        self.assertTrue(all("decision" not in h for h in first["history"]))
        game = result["game"]
        if not game["done"]:
            status,result = self.request('/api/action',{"hand_number":game["hand_number"],"revision":game["revision"],"action":"fold"})
            self.assertEqual(status,200,result)
            game = result["game"]
        self.assertTrue(game["done"])
        status,result = self.request('/api/next',{"hand_number":game["hand_number"],"revision":game["revision"],"practice_mode":"normal"})
        self.assertEqual(status,200,result)
        self.assertEqual(result["frames"][0]["practice_mode"],"normal")
        self.assertEqual(result["frames"][0]["street"],"プリフロップ")
        self.assertTrue(all(p["stack"] + p["total_paid"] == 200 for p in result["frames"][0]["players"]))
        self.assertEqual(result["game"]["hand_number"],2)
        self.assertEqual(self.request('/api/new',{"practice_mode":"bogus"})[0],400)
