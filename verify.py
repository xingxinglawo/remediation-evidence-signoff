import unittest
from app import app, load_sample
from engine import evaluate
from fastapi.testclient import TestClient

class SignedEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.data = load_sample()

    def test_valid_package(self):
        self.assertEqual(evaluate(self.data)["metrics"]["通过"], 6)

    def test_edited_attachment(self):
        self.data["attachment"] += "edited"
        self.assertEqual(evaluate(self.data)["rows"][2]["状态"], "拦截")

    def test_signed_field_tampering(self):
        self.data["review"]["body"]["outcome"] = "pending"
        result = evaluate(self.data)
        self.assertEqual(result["rows"][1]["状态"], "拦截")
        self.assertEqual(result["rows"][5]["状态"], "拦截")

    def test_different_ticket(self):
        self.data["expected_ticket"] = "DEMO-OTHER"
        self.assertEqual(evaluate(self.data)["rows"][3]["状态"], "拦截")

    def test_role_substitution(self):
        self.data["review"]["key_id"] = self.data["submission"]["key_id"]
        self.assertEqual(evaluate(self.data)["rows"][1]["依据"], "签名角色不受信")

    def test_revocation_blocks_preexisting_signature(self):
        self.data["as_of"] = "2026-12-01T10:00:00+08:00"
        self.assertEqual(evaluate(self.data)["rows"][1]["依据"], "签名密钥已失效或时间异常")

    def test_http(self):
        with TestClient(app) as client:
            self.assertEqual(client.post("/api/evaluate", json=self.data).json()["decision"], "证据可归档")
            self.assertEqual(client.post("/api/evaluate", json={}).status_code, 422)

if __name__ == "__main__":
    unittest.main(verbosity=2)
