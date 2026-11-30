# Architecture and engineering constraints

## Data plane
Android `VpnService` captures traffic only after explicit user consent. A native tunnel engine forwards selected app traffic to a relay. The relay must use a supported, audited tunnel protocol; do not invent a cryptographic protocol. Per-app routing uses Android's allowed/disallowed application APIs. The first release should support a small, verified game list before claiming universal game support.

## Control plane
The FastAPI service stores node inventory and receives client-side measurements. Route scores are advisory and must be validated against real traffic. The current score is:
`RTT + 1.8 × jitter + 12 × packet-loss-percent`.
Weights must be calibrated using real game-session outcomes, not assumed optimal.

## Relay fleet
Deploy relays in multiple candidate regions only after measuring carrier-to-node and node-to-game paths. Required production work includes WireGuard key lifecycle, firewall rules, UDP reachability, capacity limits, DDoS protection, health probes, automated provisioning, and safe failover. Never commit private keys or node credentials.

## Measurement
Report median and p95 RTT, jitter, packet loss, route changes, and session stability. Distinguish ICMP, HTTPS, tunnel RTT, and in-game telemetry; they are not interchangeable. Compare direct and relayed paths on the same access network and at the same time.

## Android and Play
The app must use Android's VPN consent flow, foreground service requirements, clear disclosure, and a privacy policy. Game traffic interception and app targeting must comply with Google Play VPN and device/network abuse policies. No hidden traffic capture, credential collection, or bypass of game anti-cheat/security controls.
