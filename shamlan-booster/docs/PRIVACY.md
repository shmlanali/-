# SHAMLAN BOOSTER — Development-build privacy disclosure

SHAMLAN BOOSTER imports a WireGuard configuration selected by the user. The profile contains a private key and server endpoint; the app stores the profile encrypted with AES-GCM using a key held by Android Keystore.

When the user explicitly connects and approves Android's VPN permission, the WireGuard tunnel routes only the selected, installed game package IDs through the endpoint contained in that imported profile. The app does not send game credentials, chat content, or profile contents to a SHAMLAN analytics service. No analytics SDK is included in this build.

The remote relay necessarily receives the routed app's network traffic and can observe the user's public IP address, destination IPs, timing, and traffic volume. The relay operator may be able to observe unencrypted application traffic. Use only a relay the user trusts and rely on end-to-end encrypted game services.

The app currently does not implement accounts, subscriptions, telemetry upload, advertising, or remote configuration. Ping, jitter, packet loss, and in-game latency are not currently measured or uploaded.

This document describes the development build. Before Google Play distribution, review and expand it with the final hosting operator identity, retention details, contact address, and applicable legal requirements.
