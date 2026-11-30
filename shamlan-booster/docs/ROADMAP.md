# Delivery roadmap

## Phase 0 — foundation (current)
- Android Compose shell and project identity.
- Control-plane API for health, node inventory, and telemetry-based route recommendations.
- CI jobs for backend tests and Android debug compilation.

## Phase 1 — working Android tunnel
- Integrate a maintained WireGuard Android tunnel library.
- Implement Android VPN consent and foreground service lifecycle.
- Add explicit per-app routing and app selection.
- Verify DNS behavior, IPv4/IPv6, MTU, reconnect, battery use, and leak protection.
- Do not advertise acceleration until the app carries traffic and real tests pass.

## Phase 2 — relay infrastructure
- Provision geographically diverse UDP relays.
- Automated key provisioning and rotation; secrets stored outside Git.
- Node health checks, capacity telemetry, DDoS protection, and failover.
- Benchmark direct vs relay routes for actual target game regions and carriers.

## Phase 3 — adaptive routing
- Per-game profiles and region mapping.
- Warm-up probes, route scoring calibrated from field data, hysteresis to avoid route flapping.
- Session telemetry with consent and data minimization.
- A/B tests against direct connection and competing boosters.

## Phase 4 — commercial release
- Authentication, subscriptions, entitlements, customer support and admin console.
- Privacy policy, terms, data retention, security review, penetration testing.
- Google Play VPN declaration, foreground-service compliance, store assets and staged rollout.

## Phase 3 — multipath bonding (planned)

- Keep one logical client-facing tunnel endpoint while maintaining multiple authenticated relay paths internally.
- Build a session coordinator and packet data plane with sequence numbers, path IDs, bounded reordering, deduplication, and per-path pacing.
- Begin with two paths and retain a safe single-path fallback.
- Use latency-aware scheduling for game packets; use weighted striping for throughput-oriented traffic only when tests prove capacity is additive.
- Test direct, single-relay, and multipath modes under controlled network conditions before enabling multipath by default.
- See [MULTIPATH_BONDING.md](MULTIPATH_BONDING.md) for the architecture and constraints.

## Release gates
A release must not claim lower ping unless repeated controlled tests show statistically meaningful improvement without unacceptable packet loss, instability, or battery cost. All displayed metrics must be measured, timestamped, and labeled by measurement type.
