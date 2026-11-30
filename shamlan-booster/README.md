# SHAMLAN BOOSTER

Android-first game-network optimization platform. This repository currently contains the first engineering scaffold: an Android dashboard shell and a small routing-control API. It is **not yet a working game VPN** and does not claim to reduce latency until the packet tunnel, node fleet, and real device tests are implemented.

## Product goals
- One-tap game-session acceleration for supported Android games.
- Per-game traffic handling, subject to Android VPNService and Play policy.
- Multi-region relay network with measured paths.
- Live RTT, jitter, loss, route health, and automatic failover.
- Account, subscription, abuse-prevention, and operator tooling before public launch.

## Repository layout
- `android/`: native Android app (Kotlin + Jetpack Compose).
- `backend/`: routing control-plane API and unit tests.
- `docs/`: architecture, security, rollout and measurement plan.
- `infra/`: reserved for reproducible node deployment and observability.

## Current status
- [x] Isolated project scaffold in its own Git branch and directory.
- [x] Android UI shell.
- [x] Backend health, node inventory and route-scoring API.
- [ ] Real WireGuard/ userspace packet tunnel integration.
- [ ] Relay nodes in multiple regions.
- [ ] Android per-app VPN allowlist and foreground-service lifecycle.
- [ ] End-to-end tests on real mobile networks and actual game sessions.
- [ ] Billing, privacy disclosures, abuse controls, and Play release compliance.

## Run the backend locally
```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

Health: `GET /health`. API docs: `/docs`.

## Important
A relay can improve a route only when the carrier's route to that relay plus the relay-to-game route is better than the direct path. Hosting budget alone cannot guarantee a lower ping. Every route recommendation must be based on measurements from the player's network and the target game region. Do not ship simulated metrics as real measurements.
