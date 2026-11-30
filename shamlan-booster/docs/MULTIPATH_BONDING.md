# SHAMLAN Multipath Bonding Design

## Objective

Present one logical SHAMLAN entry endpoint to the Android client while using multiple independently measured relay paths behind it. The goal is higher aggregate throughput where the access network and destination permit it, with lower or more stable latency only when measurements prove that a relay path is better than the direct path.

This is a multipath tunnel design, not simple port aggregation. Opening several ports or TCP/UDP sockets does not combine their bandwidth by itself.

## Proposed topology

Android client
  -> one logical tunnel interface / one client-facing endpoint
  -> ingress relay (session coordinator)
  -> path A relay ----  -> path B relay -----+-> egress relay near the destination region -> game service
  -> path C relay ----/

The client-facing endpoint is logically singular. Internally, the tunnel maintains multiple authenticated paths. The ingress and egress components coordinate sequence numbers, path health, congestion, and reassembly. A deployment may co-locate ingress and egress for an initial prototype, but geographically separated relays are required to test genuine path diversity.

## Transport and packet handling

- Start with a userspace UDP tunnel protocol with authenticated encryption and per-session keys.
- Add a compact packet header containing session ID, packet sequence, path ID, timestamp, and flags.
- Use independent congestion and pacing state per path; never send blindly at line rate.
- Use weighted striping only for traffic classes where reordering can be tolerated.
- Duplicate selected latency-sensitive packets over two paths only when the expected benefit exceeds bandwidth cost; deduplicate at egress.
- Reorder packets in a bounded receive window and expire late packets quickly. Do not let one slow path stall all traffic.
- Keep a single-path mode as the safe default and fallback.
- Do not assume that arbitrary game UDP flows can be split across unrelated egress IPs. For a given game session, preserve a stable egress identity unless the game protocol and server behavior have been verified to tolerate path changes.

## Scheduler

Measure each path from the player's access network, not from the cloud controller alone. Track:
- smoothed RTT and RTT variation;
- packet loss and reordering;
- available throughput and queueing delay;
- path MTU and recent fragmentation;
- relay CPU, queue depth, and capacity;
- cost per GB and regional reachability.

The scheduler should:
1. Exclude unhealthy paths (timeouts, high loss, MTU failure, or relay overload).
2. Prefer the lowest-delay stable path for latency-sensitive game packets.
3. Use additional paths for bulk/background traffic or throughput tests only when measured capacity is additive.
4. Use bounded duplication for selected critical packets when loss warrants it.
5. Apply hysteresis and minimum dwell time to avoid route flapping.
6. Revert to the best single path if multipath increases RTT, jitter, loss, or reordering.

A candidate score can combine normalized RTT, jitter, loss, queue delay, and relay load. It must be calibrated with real telemetry; fixed weights are provisional, not proof of performance.

## Important network limitation

Multipath improves aggregate throughput only when the client-to-relay paths are genuinely independent enough and the receiver can reassemble traffic. If all paths share the same congested mobile carrier bottleneck, adding relays will not create extra access bandwidth. For a single game flow, splitting packets across paths can increase jitter and reordering; it may not improve game latency. The system must compare direct, single-relay, and multipath modes under controlled tests.

## Security and operations

- Authenticate every relay and client; encrypt data-plane traffic end to end between trusted tunnel endpoints.
- Never commit private keys, tokens, or relay credentials to Git.
- Enforce per-account rate limits, anti-abuse controls, quotas, and relay capacity limits.
- Use health checks and signed configuration; rotate keys.
- Minimize telemetry and avoid collecting game payload contents.
- Protect ingress/egress relays against spoofing, reflection, and denial-of-service.
- Keep control-plane APIs separate from the packet data plane.

## Delivery sequence

### Prototype 1: control-plane simulation
Implement path inventory, health state, scheduler decisions, and deterministic tests for failover and path exclusion. Clearly label all simulated measurements.

### Prototype 2: real single relay
Integrate an Android VPN tunnel and one real relay. Verify that packets traverse the tunnel, DNS and IPv4/IPv6 behavior, MTU, reconnect, and stable egress.

### Prototype 3: two-path data plane
Add sequence numbering, authenticated multipath sessions, bounded reordering, per-path congestion control, and safe single-path fallback. Test with network emulation before field testing.

### Prototype 4: field evaluation
Compare direct vs single relay vs multipath on the same device, carrier, game region, and time window. Record median/p95 RTT, jitter, loss, throughput, battery, and disconnects. Ship acceleration claims only if repeated tests demonstrate improvement.

## Release gates

No synthetic ping values may be presented as real. Do not claim lower game ping or combined bandwidth until end-to-end packet forwarding and repeated real-device measurements verify it. The Android app must obtain VPN consent and comply with Android and Google Play VPN/foreground-service requirements.
