"""Offline regression tests. No real Codex account, network, or credential files."""
import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock
from urllib.parse import unquote, urlsplit

import quota_monitor as q


SECRET = "fixture-secret-never-return"
PRIMARY = {"usedPercent": 12.5, "windowDurationMins": 300, "resetsAt": 2000000000,
           "userEmail": SECRET + "@example.invalid"}
WEEK = {"usedPercent": 99, "windowDurationMins": 10080, "resetsAt": None}
SHARED = {"limitId":"codex","primary": PRIMARY, "secondary":WEEK, "planType":"Plus",
          "credits":{"balance":SECRET}, "accountId":SECRET}
DATA = {"ignored":SECRET,"rateLimitsByLimitId":{"codex":SHARED,"other":{"primary":WEEK}}}


class QuotaTests(unittest.TestCase):
    def test_scoped_windows_allowlist(self):
        with mock.patch.object(q.time, "time", return_value=2000000001):
            got = q.sanitize(DATA)
        self.assertEqual(got, {"schema":1,"source":"codex-app-server","checkedAt":2000000001,"plan":"plus",
                               "windows":[{"durationMinutes":300,"remainingPercent":87.5,"resetsAt":2000000000},
                                          {"durationMinutes":10080,"remainingPercent":1,"resetsAt":None}]})
        self.assertNotIn(SECRET, json.dumps(got))

    def test_no_model_specific_quota_substitution(self):
        special = {**SHARED, "limitId":"special"}
        for data in ({"rateLimitsByLimitId":{"special":special}}, {"rateLimits":special},
                     {"rateLimitsByLimitId":{"codex":special}}):
            with self.assertRaises(q.QuotaError): q.sanitize(data)
        self.assertEqual(q.sanitize({"rateLimits":SHARED})["plan"], "plus")

    def test_sanitize_malformed_numbers_and_plan(self):
        for used in (True, float("nan"), -1, 101, 10**400, SECRET):
            with self.assertRaises(q.QuotaError):
                q.sanitize({"rateLimits":{"primary":{**PRIMARY, "usedPercent":used}}})
        for duration in (False, 3.5, -1):
            with self.assertRaises(q.QuotaError):
                q.sanitize({"rateLimits":{"primary":{**PRIMARY, "windowDurationMins":duration}}})
        got = q.sanitize({"rateLimits":{**SHARED,"planType":SECRET}})
        self.assertEqual(got["plan"], "unknown")

    def test_subprocess_handshake_read_quota_only(self):
        # The child is only an offline simulator; it rejects unanticipated client
        # actions and verifies that the reader declines every server-side request.
        code = """import json,sys
def get(): return json.loads(sys.stdin.readline())
def put(o): print(json.dumps(o),flush=True)
init=get()
assert init['method']=='initialize' and set(init['params'])=={'clientInfo'}
put({'id':init['id'],'result':{}})
assert get()=={'method':'initialized'}
read=get()
assert read=={'id':2,'method':'account/rateLimits/read'}
put({'method':'account/updated','params':{'ignored':'private fixture'}})
put({'id':'fixture-rq','method':'unsupported/confirmation','params':{}})
decline=get()
assert decline['id']=='fixture-rq' and decline['error']['code']==-32601 and 'result' not in decline
put({'id':read['id'],'result':%r})
assert sys.stdin.readline()==''
""" % DATA
        before = os.getcwd()
        out = q.read_quota([sys.executable, "-I", "-u", "-c", code], timeout=4)
        self.assertEqual(os.getcwd(), before)
        self.assertEqual(out["windows"][0]["remainingPercent"],87.5)
        self.assertNotIn(SECRET, json.dumps(out))

    def test_error_redaction_and_closed_channel(self):
        code = ("import sys,json; sys.stdin.readline(); print(json.dumps({'id':1,'error':"
                "{'message':%r}}),flush=True)" % SECRET)
        for cmd in (code, "pass"):
            with self.assertRaises(q.QuotaError) as err:
                q.read_quota([sys.executable,"-I","-u","-c",cmd], timeout=2)
            self.assertNotIn(SECRET, str(err.exception))

    def test_cli_override_requires_absolute(self):
        with mock.patch.dict(os.environ, {"CODEX_QUOTA_CODEX_BIN":"project/codex"}):
            with self.assertRaises(q.QuotaError): q.find_codex()

    def test_cwd_not_implicit_cli(self):
        if os.name == "nt": self.skipTest("POSIX fixture")
        with tempfile.TemporaryDirectory() as d:
            stub = pathlib.Path(d) / "codex"
            stub.write_text("test fixture", encoding="utf-8")
            stub.chmod(0o700)
            with mock.patch.dict(os.environ, {"CODEX_QUOTA_CODEX_BIN":"","PATH":d}), mock.patch.object(q.os, "getcwd", return_value=d):
                with self.assertRaises(q.QuotaError): q.find_codex()


def call_lines(requests, reader):
    payload = "\n".join(json.dumps(r) for r in requests) + "\n"
    buf = io.StringIO()
    with mock.patch.object(sys, "stdin", io.StringIO(payload)), contextlib.redirect_stdout(buf):
        q.mcp(reader)
    return [json.loads(s) for s in buf.getvalue().splitlines()]


def req(rid, method, params):
    return {"jsonrpc":"2.0", "id":rid, "method":method, "params":params}


class MCPTests(unittest.TestCase):
    def test_mcp_basics_and_no_link_default(self):
        data = q.sanitize(DATA)
        reader = mock.Mock(return_value=data)
        rs = call_lines([req(1,"initialize",{"protocolVersion":"2025-03-26"}),
                         {"jsonrpc":"2.0","method":"notifications/initialized"},
                         req(2,"tools/list",{}),req(3,"ping",{}),
                         req(4,"tools/call",{"name":"get_codex_quota"})], reader)
        self.assertEqual([r["id"] for r in rs],[1,2,3,4])
        self.assertEqual(rs[0]["result"]["protocolVersion"],"2025-03-26")
        tools = rs[1]["result"]["tools"]
        self.assertEqual(len(tools),1)
        self.assertTrue(tools[0]["annotations"]["readOnlyHint"])
        content = rs[3]["result"]["content"][0]["text"]
        self.assertIn("87.5%", content)
        self.assertNotIn("https:", content)
        self.assertNotIn(SECRET, content)
        reader.assert_called_once_with()

    def test_snapshot_link_only_for_explicit_request(self):
        data = q.sanitize(DATA)
        r, = call_lines([req(1, "tools/call", {"name":"get_codex_quota","arguments":{"includeDashboard":True}})],lambda:data)
        out = r["result"]["content"][0]["text"]
        url = out[out.index("https://"):]
        parts=urlsplit(url)
        self.assertEqual(parts.query,"")
        self.assertTrue(parts.fragment.startswith("snapshot="))
        self.assertEqual(json.loads(unquote(parts.fragment[len("snapshot="):])), data)
        self.assertNotIn(SECRET, out)

    def test_invalid_args_and_methods_do_not_call_reader(self):
        reader = mock.Mock()
        rs = call_lines([req(1, "tools/call", None),
                         req(2,"tools/call",{"name":"get_codex_quota","arguments":{"other":True}}),
                         req(3,"tools/call",{"name":"get_codex_quota","arguments":{"includeDashboard":"yes"}}),
                         req(4,"tools/call",{"name":"unavailable"}),
                         req(5,"unsupported",{}),req(6,"ping",{}),
                         {"method":"tools/call","id":7,"params":{"name":"get_codex_quota"}}], reader)
        self.assertEqual([r["error"]["code"] for r in rs if "error" in r],[-32602,-32602,-32602,-32602,-32601,-32600])
        self.assertEqual(rs[5]["result"],{})
        reader.assert_not_called()

    def test_failure_does_not_invent_quota_or_emit_secrets(self):
        r, = call_lines([req(1,"tools/call",{"name":"get_codex_quota"})],mock.Mock(side_effect=RuntimeError(SECRET)))
        self.assertTrue(r["result"]["isError"])
        self.assertNotIn(SECRET, str(r))
        self.assertNotIn("%", str(r))


if __name__ == "__main__":
    unittest.main()
