# SHAMLAN BOOSTER

Android game-only VPN routing using the official WireGuard Android tunnel engine. The client deliberately starts with one relay path. It does not stripe packets across relays, automatically hop endpoints, or fabricate ping measurements.

## Implemented in 0.2.0
- Official WireGuard userspace tunnel dependency; no custom VPN cryptography.
- Android VPN consent dialog before the tunnel starts.
- Import of a standard WireGuard `.conf` profile.
- Imported profile encrypted at rest using AES-GCM with an Android Keystore key.
- Per-app routing for supported game package IDs detected on the device.
- Live WireGuard tunnel byte counters.
- Profile validation requiring a peer endpoint and a full-tunnel AllowedIPs route.
- CI builds a debug APK and uploads it as a GitHub Actions artifact.

## Not yet complete
- No SHAMLAN-operated public relay has been provisioned or field-tested.
- No automatic user account / server enrollment service exists.
- No verified game-server RTT, jitter, packet-loss or in-game ping measurement is displayed.
- No multipath bonding or automatic failover is enabled.
- No real-device stability, leak, battery, or Google Play compliance certification has been completed.

A WireGuard interface entering the UP state is not proof that the remote peer completed a handshake or that a game route is faster. Check real traffic counters and test the game on the same network before relying on it.

## Build
Open `android/` in Android Studio or run:
```bash
cd android
gradle :app:assembleDebug
```

GitHub Actions builds the debug APK. Open the repository's Actions tab, select the latest **SHAMLAN BOOSTER Android Build** run, then download the `shamlan-booster-wireguard-apk` artifact.

## Create the first real relay
A public Ubuntu 22.04/24.04 VPS with a public IPv4 address and UDP reachability is required. Shared PHP hosting and GitHub Actions runners cannot act as a persistent WireGuard relay.

1. Provision a VPS in a region chosen only after comparing routes from the actual player ISP to the target game's region. The closest region is not necessarily the fastest.
2. Transfer `server/bootstrap-wireguard.sh` to the VPS and run it as root:
   ```bash
   sudo WG_ENDPOINT=YOUR_VPS_PUBLIC_IP bash bootstrap-wireguard.sh
   ```
3. Allow inbound UDP 51820 in the VPS provider firewall/security group. The script also adds a UFW rule when UFW is installed.
4. Securely transfer `/root/shamlan-booster/shamlan-client.conf` to Android. It contains the client private key; never publish it.
5. Install SHAMLAN BOOSTER, select a supported installed game, import that `.conf`, and press **CONNECT GAME**. Android will show its VPN permission prompt.

The bootstrap creates one WireGuard peer and routes IPv4/IPv6 through the VPS. It is a baseline for connectivity testing, not a tuned low-latency gaming network. VPS bandwidth, CPU, provider UDP filtering, IPv6 availability and upstream routes affect results. If the relay path is slower or unstable, disconnect and use the normal connection.

## Supported app package IDs
Only package IDs actually installed and visible on the device are routed:
- PUBG Mobile global / KR / VN variants
- BGMI
- Call of Duty Mobile global / Garena
- Free Fire / Free Fire MAX
- Mobile Legends

Game updates and regional editions can change package IDs. Verify new IDs before claiming support.

## Security
- Never commit WireGuard private keys, client profiles, or VPS credentials.
- Imported profiles are stored encrypted in app-private storage and can be removed in the app.
- The relay operator can observe the public source IP and connection metadata.
- The first connect displays an in-app disclosure and then requests Android's VPN consent.
- This is a debug build workflow, not a Google Play production release.
