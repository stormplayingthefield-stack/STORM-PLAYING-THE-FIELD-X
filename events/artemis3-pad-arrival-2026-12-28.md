# Observation: Artemis III Short Stack Arrives at Launch Pad 39B

**Spec:** boarding-pact-trust-layer/1
**Subject:** oakley-chr83927
**Vertiport:** id-hot-pd1-ce111435
**Recorded:** 2026-12-30
**Source:** https://ondomain.ai/l/5pd-j1 (NASA blog, 28 Dec 2026)

```json
{
  "spec": "boarding-pact-trust-layer/1",
  "observation_id": "observation_artemis3_pad_arrival",
  "subject_id": "oakley-chr83927",
  "vertiport_id": "id-hot-pd1-ce111435",
  "phenomenon": "Artemis III SLS short stack arrives at Launch Pad 39B after a 10-hour rollout from the Vehicle Assembly Building, ahead of a liquid-hydrogen tanking test",
  "region": "Kennedy Space Center, Florida, US",
  "source_uri": "https://ondomain.ai/l/5pd-j1",
  "observed_at": "2026-12-28T21:00:00Z",
  "layers": {
    "physical": "SLS core stage and solid rocket boosters on the mobile launcher, carried about 4 miles by crawler-transporter 2 from the Vehicle Assembly Building to Launch Pad 39B",
    "connectivity": "Redesigned quick-disconnect interfaces on the liquid-hydrogen umbilical line, to be verified by a tanking test at Launch Pad 39B",
    "data_fusion": "NASA's reported departure shortly after 6 a.m. EST and arrival at about 4 p.m. EST on 28 December 2026, with arrival expressed as 21:00 UTC",
    "application": "Pad arrival recorded as a sourced observation, with the tanking test and launch countdown practice still to follow"
  },
  "k_epoch": "k-epoch-2026-12-28-artemis3-pad-arrival",
  "observation_commit": "2435a0026e2620ebf8e384a48417e394fbbac47ed83aea43357063b56fe1da8b"
}
```

**Commit formula:** `observation_commit = SHA256(JCS({spec, observation_id, subject_id, vertiport_id, phenomenon, region, source_uri, observed_at, layers, k_epoch}))`

The commit attests to what the subject asserts, not to the event itself.
