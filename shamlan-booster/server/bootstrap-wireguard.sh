#!/usr/bin/env bash
set -euo pipefail

# One-relay WireGuard bootstrap for a fresh Ubuntu 22.04/24.04 VPS.
# Run as root. Optionally set WG_ENDPOINT to the VPS public IPv4 or DNS name.
# The generated client profile contains a private key. Never commit or publish it.

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run as root: sudo WG_ENDPOINT=YOUR_PUBLIC_IP bash bootstrap-wireguard.sh" >&2
  exit 1
fi
if [[ -e /etc/wireguard/wg0.conf ]]; then
  echo "/etc/wireguard/wg0.conf already exists; refusing to overwrite it." >&2
  exit 1
fi
if ! command -v apt-get >/dev/null 2>&1; then
  echo "This bootstrap currently supports Ubuntu/Debian systems with apt-get." >&2
  exit 1
fi

WG_PORT="${WG_PORT:-51820}"
if ! [[ "$WG_PORT" =~ ^[0-9]+$ ]] || (( WG_PORT < 1 || WG_PORT > 65535 )); then
  echo "WG_PORT must be between 1 and 65535." >&2
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y wireguard iptables curl

WG_SERVER_V4="10.66.66.1/24"
WG_CLIENT_V4="10.66.66.2/32"
WG_SERVER_V6="fd66:66:66::1/64"
WG_CLIENT_V6="fd66:66:66::2/128"
WG_ENDPOINT="${WG_ENDPOINT:-}"

if [[ -z "$WG_ENDPOINT" ]]; then
  WG_ENDPOINT="$(curl -4fsS --max-time 10 https://api.ipify.org || true)"
fi
if [[ -z "$WG_ENDPOINT" ]]; then
  echo "Could not detect public IPv4. Re-run with WG_ENDPOINT=YOUR_PUBLIC_IP." >&2
  exit 1
fi

WAN_IF="$(ip -4 route show default | awk 'NR==1 {print $5}')"
if [[ -z "$WAN_IF" ]]; then
  echo "Could not detect the default network interface." >&2
  exit 1
fi

install -d -m 700 /etc/wireguard /root/shamlan-booster
umask 077
SERVER_PRIVATE="$(wg genkey)"
SERVER_PUBLIC="$(printf '%s' "$SERVER_PRIVATE" | wg pubkey)"
CLIENT_PRIVATE="$(wg genkey)"
CLIENT_PUBLIC="$(printf '%s' "$CLIENT_PRIVATE" | wg pubkey)"

cat > /etc/wireguard/wg0.conf <<EOF
[Interface]
Address = $WG_SERVER_V4, $WG_SERVER_V6
ListenPort = $WG_PORT
PrivateKey = $SERVER_PRIVATE
PostUp = iptables -C FORWARD -i %i -j ACCEPT 2>/dev/null || iptables -A FORWARD -i %i -j ACCEPT; iptables -C FORWARD -o %i -j ACCEPT 2>/dev/null || iptables -A FORWARD -o %i -j ACCEPT; iptables -t nat -C POSTROUTING -o $WAN_IF -j MASQUERADE 2>/dev/null || iptables -t nat -A POSTROUTING -o $WAN_IF -j MASQUERADE; ip6tables -C FORWARD -i %i -j ACCEPT 2>/dev/null || ip6tables -A FORWARD -i %i -j ACCEPT || true; ip6tables -C FORWARD -o %i -j ACCEPT 2>/dev/null || ip6tables -A FORWARD -o %i -j ACCEPT || true; ip6tables -t nat -C POSTROUTING -o $WAN_IF -j MASQUERADE 2>/dev/null || ip6tables -t nat -A POSTROUTING -o $WAN_IF -j MASQUERADE || true
PostDown = iptables -D FORWARD -i %i -j ACCEPT 2>/dev/null || true; iptables -D FORWARD -o %i -j ACCEPT 2>/dev/null || true; iptables -t nat -D POSTROUTING -o $WAN_IF -j MASQUERADE 2>/dev/null || true; ip6tables -D FORWARD -i %i -j ACCEPT 2>/dev/null || true; ip6tables -D FORWARD -o %i -j ACCEPT 2>/dev/null || true; ip6tables -t nat -D POSTROUTING -o $WAN_IF -j MASQUERADE 2>/dev/null || true

[Peer]
PublicKey = $CLIENT_PUBLIC
AllowedIPs = $WG_CLIENT_V4, $WG_CLIENT_V6
EOF

cat > /etc/sysctl.d/99-shamlan-wireguard.conf <<'EOF'
net.ipv4.ip_forward=1
net.ipv6.conf.all.forwarding=1
EOF
sysctl --system >/dev/null

cat > /root/shamlan-booster/shamlan-client.conf <<EOF
[Interface]
PrivateKey = $CLIENT_PRIVATE
Address = $WG_CLIENT_V4, $WG_CLIENT_V6
DNS = 1.1.1.1, 1.0.0.1

[Peer]
PublicKey = $SERVER_PUBLIC
Endpoint = $WG_ENDPOINT:$WG_PORT
AllowedIPs = 0.0.0.0/0, ::/0
PersistentKeepalive = 25
EOF
chmod 600 /root/shamlan-booster/shamlan-client.conf /etc/wireguard/wg0.conf

if command -v ufw >/dev/null 2>&1; then
  ufw allow "$WG_PORT/udp" || true
fi

systemctl enable --now wg-quick@wg0
wg show wg0

echo
echo "WireGuard relay started."
echo "Client profile: /root/shamlan-booster/shamlan-client.conf (private; mode 600)"
echo "UDP port: $WG_PORT"
echo "WAN interface: $WAN_IF"
echo "IMPORTANT: also allow UDP $WG_PORT in the VPS provider firewall/security group."
echo "IPv6 is routed into the tunnel; if the VPS has no public IPv6 egress, IPv6 game traffic will not exit."
echo "Transfer the client profile securely to Android, then import it in SHAMLAN BOOSTER."
echo "Do not publish the profile, paste it into chat, or commit it to Git."
