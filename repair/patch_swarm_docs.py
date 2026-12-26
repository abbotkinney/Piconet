#!/usr/bin/env python3
from pathlib import Path
import sys

root = Path(sys.argv[1])
cap = root / "app/src/main/java/org/lweb/launcher/LwebRadioCapabilities.java"
s = cap.read_text(encoding="utf-8")
s = s.replace("  — Multi-peer relay/routing is not implemented", "  ✓ Multi-peer encrypted server: up to 7 authenticated peers; explicit bridge leases, duplicate suppression, and bounded-hop forwarding")
s = s.replace("  — Multiple concurrent room peers/relay routing are not implemented", "  ✓ Multiple concurrent peer data-path requests; device limits apply; shared encrypted multi-peer room socket and bridge forwarding")
cap.write_text(s, encoding="utf-8")

readme = root / "README.md"
s = readme.read_text(encoding="utf-8")
s = s.replace(
    "The Android app currently contains working protocol components and direct-radio paths, but it is NOT yet a complete multi-peer mesh and must not be treated as an emergency or sole communications channel.",
    "The Android app now contains a bounded multi-peer encrypted swarm transport with explicit relay leases. It still requires physical multi-device validation and must not be treated as an emergency or sole communications channel."
)
s = s.replace(
    "- Bounded encrypted room records, strict UTF-8 decoding, and sequence/replay-gap rejection.",
    "- Bounded encrypted room records, strict UTF-8 decoding, and sequence/replay-gap rejection.\n- Multi-peer room server accepting up to seven authenticated peers simultaneously.\n- BLE-key-bound room admission, ongoing peer authorization checks, and explicit 30-minute bridge leases.\n- Message IDs, duplicate suppression, strict UTF-8 payloads, and a maximum seven-hop relay envelope."
)
s = s.replace(
    "- The Wi-Fi room socket currently supports one connected peer per socket instance.",
    "- A room host supports up to seven simultaneous encrypted peer sessions; each phone can still join only the radio group/path supported by its Android hardware."
)
s = s.replace(
    "- Wi-Fi Aware currently maintains one active data-path request per controller.",
    "- Wi-Fi Aware now tracks multiple concurrent peer data-path requests, but simultaneous paths and radio coexistence remain device/firmware dependent."
)
s = s.replace(
    "- The room manager is state logic only. It is not connected to a packet-forwarding or multi-hop relay engine.",
    "- Relay is opportunistic and lease-gated: a node forwards traffic received from a peer only while that peer has an active bridge lease. There is no durable store-and-forward when links are offline."
)
s = s.replace(
    "- Wi-Fi channel identity proof establishes possession of an Ed25519 key; it does not establish room membership approval or a trusted contact relationship.",
    "- Wi-Fi channel identity proof establishes possession of an Ed25519 key; the app additionally requires a matching BLE-authenticated room member before admitting a peer. There is no standalone invitation mechanism."
)
s = s.replace(
    "Multi-peer routing, relay authorization, and store-and-forward require implementation and separate multi-device tests.",
    "Validate three or more physical devices with an explicitly authorized bridge, unauthorized relay denial, duplicate/loop suppression, peer churn, and simultaneous Aware/Direct sessions. Durable store-and-forward is still not implemented."
)
s = s.replace("- Relay is opportunistic and lease-gated: a node forwards traffic received from a peer only while that peer has an active bridge lease. There is no durable store-and-forward when links are offline.", "- Relay is opportunistic and lease-gated: a node forwards traffic received from a peer only while that peer has an active bridge lease. There is no durable store-and-forward when links are offline.\\n- Relay peers can read plaintext messages while forwarding; per-link encryption does not provide end-to-end origin signatures. Only grant bridge leases to trusted peers.")
readme.write_text(s, encoding="utf-8")
