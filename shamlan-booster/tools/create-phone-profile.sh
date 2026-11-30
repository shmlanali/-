#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

# Create a PRIVATE WireGuard profile on the Android device.
# This uses the existing SHAMLAN phone key and the existing Codespaces peer.
# It does not create a public UDP endpoint or open firewall ports.

PHONE_KEY="${PHONE_KEY:-$HOME/shamlan_private.key}"
OUTPUT="${OUTPUT:-$HOME/shamlan.conf}"
EXPECTED_PHONE_PUBLIC="wYi0ylzKJ5SyEgBIcFBMjr+KYV3BeCOBILppDhNY/Rg="
SERVER_PUBLIC="jDKCM946CdHVqN1UpkkyY6r+GP3XF2+jGGUolqkWt3o="
WG_PORT="${WG_PORT:-49270}"

if ! command -v wg >/dev/null 2>&1; then
  echo "ERROR: wireguard-tools is missing. In Termux run: pkg install wireguard-tools"
  exit 1
fi

if [[ ! -r "$PHONE_KEY" ]]; then
  echo "ERROR: phone private key not found at: $PHONE_KEY"
  echo "Keep the existing key at ~/shamlan_private.key. Do not paste it into chat or GitHub."
  exit 1
fi

ACTUAL_PHONE_PUBLIC="$(wg pubkey < "$PHONE_KEY")"
if [[ "$ACTUAL_PHONE_PUBLIC" != "$EXPECTED_PHONE_PUBLIC" ]]; then
  echo "ERROR: this private key does not match the existing SHAMLAN phone peer."
  echo "No profile was created. Do not generate a replacement key."
  exit 1
fi

echo "Enter the REAL public IPv4/DNS name that forwards UDP port $WG_PORT to the WireGuard server."
echo "Do not enter the Codespaces outbound IP unless UDP inbound has been independently verified."
read -r -p "Server public endpoint (host or IPv4): " ENDPOINT_HOST

if [[ -z "$ENDPOINT_HOST" || "$ENDPOINT_HOST" == *:* || "$ENDPOINT_HOST" == *[[:space:]]* ]]; then
  echo "ERROR: enter a hostname or IPv4 only, without a port."
  exit 1
fi

PHONE_PRIVATE="$(cat "$PHONE_KEY")"
umask 077
cat > "$OUTPUT" <<EOF
[Interface]
PrivateKey = $PHONE_PRIVATE
Address = 10.77.0.2/32
DNS = 1.1.1.1

[Peer]
PublicKey = $SERVER_PUBLIC
Endpoint = $ENDPOINT_HOST:$WG_PORT
AllowedIPs = 10.77.0.0/24
PersistentKeepalive = 25
EOF
unset PHONE_PRIVATE

chmod 600 "$OUTPUT"
echo
echo "Created private profile: $OUTPUT"
echo "Import this file into the WireGuard Android app."
echo "This profile only routes SHAMLAN tunnel subnet traffic for the initial connection test."
echo "A successful handshake still requires the entered endpoint to accept/forward UDP $WG_PORT"
echo "and the server to keep the matching phone peer configured."
