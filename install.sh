#!/usr/bin/env bash
# Installs (or updates) studio-mcp-bridge for the current user. No root needed.
#   ./install.sh              install
#   ./install.sh --uninstall  remove it
set -euo pipefail

src="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/studio-mcp-bridge"
bin="$HOME/.local/bin/studio-mcp-bridge"
app="${XDG_DATA_HOME:-$HOME/.local/share}/applications/studio-mcp-bridge.desktop"

case "${1:-}" in
  --uninstall)
    [ -x "$bin" ] && "$bin" --stop || true
    rm -f "$bin" "$app"
    echo "Removed. If you added it to Claude Code: claude mcp remove -s user roblox-studio"
    exit 0 ;;
  "") ;;
  *) echo "Usage: $0 [--uninstall]" >&2; exit 2 ;;
esac

command -v python3 >/dev/null || { echo "python3 is required." >&2; exit 1; }
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' \
  || { echo "Python 3.9 or newer is required." >&2; exit 1; }

mkdir -p "$(dirname "$bin")" "$(dirname "$app")"
if [ -e "$bin" ] && ! cmp -s "$src" "$bin"; then
  cp -p "$bin" "$bin.bak"
  echo "Previous version kept as $bin.bak"
fi
install -m 755 "$src" "$bin.new"
mv -f "$bin.new" "$bin"          # atomic: running sessions are not disturbed

cat > "$app" <<EOF
[Desktop Entry]
Type=Application
Name=Studio MCP Bridge
Comment=Connect AI agents to Roblox Studio
Comment[fr]=Relier les agents IA à Roblox Studio
Exec="$bin" --ui
Icon=network-transmit-receive
Terminal=false
Categories=Development;
EOF

echo "Installed: $bin"
echo
echo "Claude Code:        claude mcp add -s user roblox-studio -- \"$bin\""
echo "Control panel:      \"$bin\" --ui   (also in your applications menu)"
echo "After an update:    \"$bin\" --restart   (interrupts running calls)"
