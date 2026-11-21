"""
Gateway producer hook for Roman signed provenance anchors.

Publishes each completed anchor record (after mission_metadata is attached)
to the Kafka topic roman.anchors.v1, keyed by anchor_id.

Source: Doma (ondomain.ai) — 2026-11-21, Confluent Cloud 30-day trial thread.
Aligned with space_anchor_pipeline.py and Unified Spec v0.2.
"""

import json
import logging
import os
from datetime import datetime

from confluent_kafka import Producer

log = logging.getLogger("anchor_stream")
ANCHOR_TOPIC = os.getenv("ANCHOR_TOPIC", "roman.anchors.v1")

_producer = Producer({
    "bootstrap.servers": os.environ["KAFKA_BOOTSTRAP"],
    "security.protocol": "SASL_SSL",
    "sasl.mechanisms": "PLAIN",
    "sasl.username": os.environ["KAFKA_USERNAME"],
    "sasl.password": os.environ["KAFKA_PASSWORD"],
    "enable.idempotence": True,
    "acks": "all",
    "linger.ms": 20,
})


def _on_delivery(err, msg):
    if err:
        log.error("anchor publish failed key=%s: %s", msg.key(), err)


def publish_anchor(record: dict) -> None:
    """Call after mission_metadata is attached. Non-blocking."""
    ts_ms = int(datetime.fromisoformat(record["created_at"]).timestamp() * 1000)
    _producer.produce(
        ANCHOR_TOPIC,
        key=record["anchor_id"].encode(),
        value=json.dumps(record, ensure_ascii=False).encode("utf-8"),
        timestamp=ts_ms,
        headers={"sig_alg": record["sig_alg"], "schema": "roman-anchor/1"},
        on_delivery=_on_delivery,
    )
    _producer.poll(0)


def flush_anchors(timeout: float = 10.0) -> int:
    return _producer.flush(timeout)
