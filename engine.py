from base64 import b64decode
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

TITLE = "安检整改证据双签台"
DESCRIPTION = "验证安检记录和整改复验两份签名，检查附件摘要、签名角色及记录是否属于当前工单。"

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")

def moment(value):
    result = datetime.fromisoformat(value)
    if result.utcoffset() is None:
        raise ValueError("证据时间必须带时区")
    return result

def load_trust():
    return json.loads(Path(__file__).with_name("可信公钥.json").read_text(encoding="utf-8"))

def signed_record(record, role, trust, now):
    key = trust.get(record["key_id"])
    if not key or key["role"] != role:
        return "签名角色不受信"
    body = record["body"]
    signed = moment(body["signed_at"])
    if (not moment(key["valid_from"]) <= signed <= now < moment(key["valid_to"])
            or (key.get("revoked_at") and now >= moment(key["revoked_at"]))):
        return "签名密钥已失效或时间异常"
    try:
        public_key = Ed25519PublicKey.from_public_bytes(b64decode(key["public_key"], validate=True))
        public_key.verify(b64decode(record["signature"], validate=True), canonical(body))
    except (ValueError, InvalidSignature):
        return "签名验证失败"
    return ""

def evaluate(data):
    trust = load_trust()
    now = moment(data["as_of"])
    if not re.fullmatch(r"[0-9a-f]{64}", data["expected_release"]):
        raise ValueError("需提供发布摘要")
    submitted, reviewed = data["submission"], data["review"]
    a, b = submitted["body"], reviewed["body"]
    current = sha256(data["attachment"].encode("utf-8")).hexdigest()
    verdicts = [
        ("安检签名", signed_record(submitted, "assessor", trust, now)),
        ("复验签名", signed_record(reviewed, "reviewer", trust, now)),
        ("附件完整性", "" if current == a["attachment_sha256"] else "附件摘要不符"),
        ("当前工单与版本", "" if a["ticket"] == b["ticket"] == data["expected_ticket"]
         and a["release"] == b["release"] == data["expected_release"] else "工单或版本不符"),
        ("复验绑定", "" if sha256(canonical(a)).hexdigest() == b["submission_sha256"]
         and moment(a["signed_at"]) <= moment(b["signed_at"]) else "复验指向其他记录或早于提交"),
        ("复核结论", "" if b["outcome"] == "fixed" else "尚未确认整改"),
    ]
    failures = sum(bool(problem) for _, problem in verdicts)
    return {"decision": "退回复核" if failures else "证据可归档", "metrics": {
        "通过": len(verdicts) - failures, "拦截": failures}, "rows": [
        {"验证项": name, "状态": "拦截" if problem else "通过", "依据": problem or "校验通过"}
        for name, problem in verdicts]}
