# SHAMLAN BOOSTER experiment protocol

## Objective
Find a route that improves the player's actual path to a specific game region without hiding regressions in jitter, loss, disconnects, or battery use.

## Measurement layers (never mix them)
1. **Probe RTT:** ICMP or HTTPS response time to a probe endpoint. Useful for screening only.
2. **Relay tunnel RTT:** measured reachability through the tunnel to a controlled endpoint.
3. **Game-session latency:** in-game network indicator or approved game telemetry. This is the outcome that matters.
4. **Jitter and loss:** report alongside RTT; a lower median with unstable loss is not a win.

## Repeatable experiment
- Capture a 2-minute direct baseline on the same device, SIM/Wi-Fi, location and game region.
- Test each candidate relay for at least 2 minutes after tunnel warm-up.
- Repeat in alternating order (direct, relay A, direct, relay B) to reduce time-of-day bias.
- Record median and p95 RTT, jitter, packet loss, disconnect count and sample count.
- Reject a route if it causes material packet loss or disconnects even when median RTT is lower.
- Require repeated improvement across at least 3 sessions before promoting a route profile.

## Adaptive routing safeguards
- Do not switch on one noisy sample.
- Use an 8% minimum score improvement before switching away from a healthy current route.
- Apply a cooldown after switching and roll back if loss or p95 latency regresses.
- Keep a direct fallback and make tunnel state visible to the player.

## Honesty and privacy
- Never generate synthetic values for live metrics.
- Every sample must carry timestamp, probe type, destination and source network context.
- Collect the minimum telemetry needed; avoid collecting game content or unrelated traffic.
- Do not claim a PUBG ping improvement based only on a public HTTPS probe.
