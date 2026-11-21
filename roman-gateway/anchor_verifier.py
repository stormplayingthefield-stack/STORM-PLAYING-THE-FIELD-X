"""
Verifier consumer for Roman signed provenance anchors.

Consumes roman.anchors.v1, rebuilds the canonical payload exactly as
_canonical_json does in space_anchor_pipeline.py, verifies the ML-DSA-65
signature with liboqs, and routes results:

  - pass  → roman.anchors.verified.v1
  - fail  → twin.quarantine.v1  (failed_check named; never auto-releases)

Source: Doma (ondomain.ai) — 2026-11-21, Confluent Cloud 30-day trial thread.
Aligned with space_anchor_pipeline.py and Unified Spec v0.2 (IF-08 order).
"""

import base64
import hashlib
import json
import logging
import os
from datetime import datetime, timezone

import oqs
from confluent_kafka import Consumer, Producer

log = logging.getLogger("anchor_verifier")
IN_TOPIC = "roman.anchors.v1"
OK_TOPIC = "roman.anchors.verified.v1"
Q_TOPIC = "twin.quarantine.v1"
SIGNED_FIELDS = (
    "anchor_id",
    "created_at",
    "target_body",
    "payload_mass_kg",
    "aggregate_content_sha256",
    "instruments",
    "sig_alg",
)
ALLOWED_ALGS = {"ML-DSA-65"}
MAX_AGE_H = float(os.getenv("MAX_AGE_HOURS", "0"))  # 0 = off (archive replay)

with open(os.environ["SIGNER_PUBKEY_PATH"], "rb") as f:
    PUBKEY = f.read()

seen = set()  # bench only; persist this for production


def canonical(obj) -> bytes:
    """Must match _canonical_json exactly."""
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def check(rec):
    """None if valid, else the first failing check (IF-08 order)."""
    alg = rec.get("sig_alg")
    if alg not in ALLOWED_ALGS:
        return "suite_not_allowed"
    try:
        msg = canonical({k: rec[k] for k in SIGNED_FIELDS})
    except KeyError as e:
        return f"missing_field:{e.args[0]}"
    if hashlib.sha256(msg).hexdigest() != rec.get("message_sha256"):
        return "message_hash_mismatch"
    if rec.get("signature_encoding") != "base64":
        return "bad_signature_encoding"
    try:
        sig = base64.b64decode(rec["signature"], validate=True)
    except Exception:
        return "bad_signature_encoding"
    with oqs.Signature(alg) as v:
        if not v.verify(msg, sig, PUBKEY):
            return "signature_invalid"
    if MAX_AGE_H:
        age = datetime.now(timezone.utc) - datetime.fromisoformat(rec["created_at"])
        if age.total_seconds() > MAX_AGE_H * 3600:
            return "stale_epoch"
    if rec["anchor_id"] in seen:
        return "replay"
    return None


def main():
    conf = {
        "bootstrap.servers": os.environ["KAFKA_BOOTSTRAP"],
        "security.protocol": "SASL_SSL",
        "sasl.mechanisms": "PLAIN",
        "sasl.username": os.environ["KAFKA_USERNAME"],
        "sasl.password": os.environ["KAFKA_PASSWORD"],
    }
    c = Consumer({
        **conf,
        "group.id": "roman-anchor-verifier",
        "enable.auto.commit": False,
        "auto.offset.reset": "earliest",
    })
    p = Producer({**conf, "enable.idempotence": True, "acks": "all"})
    c.subscribe([IN_TOPIC])
    while True:
        m = c.poll(1.0)
        if m is None:
            continue
        if m.error():
            log.error(m.error())
            continue
        now = datetime.now(timezone.utc).isoformat()
        try:
            rec = json.loads(m.value())
            failed = check(rec)
        except Exception as e:
            rec = {"raw": (m.value() or b"").decode("utf-8", "replace")}
            failed = f"unparseable:{type(e).__name__}"
        if failed is None:
            seen.add(rec["anchor_id"])
            out = {**rec, "verified_at": now, "mission_metadata_signed": False}
            p.produce(OK_TOPIC, key=m.key(), value=canonical(out))
        else:
            out = {
                "failed_check": failed,
                "quarantined_at": now,
                "source_topic": IN_TOPIC,
                "source_offset": m.offset(),
                "record": rec,
            }
            p.produce(Q_TOPIC, key=m.key(), value=canonical(out))
        p.flush()
        c.commit(message=m, asynchronous=False)


if __name__ == "__main__":
    main()
