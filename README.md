# studio-mcp-bridge

Connect AI agents (Claude Code, Cursor, any MCP client) to **Roblox Studio on Linux**, where Studio runs through [Vinegar](https://vinegarhq.org).

*[Lire en français](README.fr.md)*

![Control panel](docs/interface.png)

## Why

Studio ships an MCP server, `StudioMCP.exe`, but on Linux it has to run under Wine, and each AI session starts its own copy. Only one can own the port Studio connects to, so the other sessions get nothing, and closing the wrong one cuts the link.

This bridge runs a single `StudioMCP.exe` in the background and shares it between all your sessions. It finds the installed Studio version by itself, restarts StudioMCP when it crashes or freezes, and brings sessions back without you doing anything.

## Install

You need Python 3.9+, and Studio installed with Vinegar and started at least once. There is nothing else to install.

```sh
git clone https://github.com/youtsuhodev/studio-mcp-bridge.git
cd studio-mcp-bridge
./install.sh
claude mcp add -s user roblox-studio -- ~/.local/bin/studio-mcp-bridge
```

For other MCP clients:

```json
{ "mcpServers": { "roblox-studio": { "command": "/home/you/.local/bin/studio-mcp-bridge" } } }
```

Then open a place in Studio and check that its MCP server is enabled in the Assistant settings.

## Use

| Command | What it does |
| --- | --- |
| `studio-mcp-bridge --ui` | Control panel in your browser |
| `studio-mcp-bridge --status` | Detailed status (`--json` for scripts) |
| `studio-mcp-bridge --restart` | Restart; open sessions come back by themselves |
| `studio-mcp-bridge --stop` | Stop until `--start` or a new AI session |

The panel only listens on your own computer and is protected by a random key. It closes about 3 minutes after you close the page.

## Settings

Environment variables, all optional. Durations are in seconds.

| Variable | Default | Meaning |
| --- | --- | --- |
| `STUDIO_MCP_BRIDGE_VINEGAR` | detected | Vinegar data folder |
| `STUDIO_MCP_BRIDGE_LANG` | system | `fr` or `en` |
| `STUDIO_MCP_BRIDGE_CALL_TIMEOUT` | 900 | Give up on an unanswered call (`0`: never) |
| `STUDIO_MCP_BRIDGE_READY_TIMEOUT` | 60 | How long a call waits for StudioMCP |
| `STUDIO_MCP_BRIDGE_INIT_TIMEOUT` | 120 | Restart a StudioMCP that stays silent at startup |
| `STUDIO_MCP_BRIDGE_PING_TIMEOUT` | 90 | Restart a frozen StudioMCP |

## Known limits

- Used with the Flatpak version of Vinegar. The native version is detected but has not been tested.
- When StudioMCP asks the AI a question (a confirmation, for example), the bridge passes it on only if a single session is active. Otherwise it declines, because it cannot tell which session is meant.
- A single answer from Studio cannot exceed 64 MB.

## Development

`python3 -B tests/test_pont.py` runs everything against a fake StudioMCP, without touching Studio or a running bridge. The log is in `~/.cache/studio-mcp-bridge.log`; it can contain names from your projects, so read it before sharing it.

MIT license. Not affiliated with Roblox or Vinegar.
