# Roman Gateway

Signed provenance anchors for the Nancy Grace Roman Space Telescope Digital Twin path.

## Files

| File | Role |
|------|------|
| `space_anchor_pipeline.py` | Core multi-instrument anchoring + ML-DSA-65 signing |
| `anchor_stream.py` | Kafka producer hook — publishes completed anchors to `roman.anchors.v1` |
| `anchor_verifier.py` | Kafka consumer — verifies signatures, routes to verified or quarantine topics |

## Topics

| Topic | Purpose |
|-------|---------|
| `roman.anchors.v1` | Raw signed anchors from the gateway |
| `roman.anchors.verified.v1` | Anchors that passed ML-DSA-65 verification |
| `twin.quarantine.v1` | Failed checks (named); never auto-released |

## Environment

```
KAFKA_BOOTSTRAP=
KAFKA_USERNAME=
KAFKA_PASSWORD=
SIGNER_PUBKEY_PATH=   # path to ML-DSA-65 public key (bench)
ANCHOR_TOPIC=roman.anchors.v1   # optional override
MAX_AGE_HOURS=0                 # optional; 0 = disable age check
```

Works on both Confluent Cloud (current 30-day trial) and IBM Event Streams by changing the four connection variables.

## Integration note (gateway_server.py)

```python
from anchor_stream import publish_anchor, flush_anchors

record = space_anchor_multi_instrument(...)
record["mission_metadata"] = mission_metadata
publish_anchor(record)
return record

@app.on_event("shutdown")
def _drain():
    flush_anchors()
```

## Source

Producer and verifier authored by Doma (ondomain.ai) against `space_anchor_pipeline.py` and Unified Spec v0.2, 2026-11-21.

Part of the Boarding Pact Trust Layer / solid-001 Sovereign Stack.
