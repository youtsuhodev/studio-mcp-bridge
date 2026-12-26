# studio-mcp-bridge

Relie les agents IA (Claude Code, Cursor, tout client MCP) à **Roblox Studio sous Linux**, où Studio tourne grâce à [Vinegar](https://vinegarhq.org).

*[Read in English](README.md)*

![Interface](docs/interface.png)

## Pourquoi

Studio est livré avec un serveur MCP, `StudioMCP.exe`, mais sous Linux il doit tourner avec Wine, et chaque session d'IA lance le sien. Un seul peut occuper le port où Studio se connecte : les autres sessions ne reçoivent rien, et fermer la mauvaise coupe le lien.

Ce pont fait tourner un seul `StudioMCP.exe` en arrière-plan et le partage entre toutes tes sessions. Il trouve tout seul la version de Studio installée, relance StudioMCP s'il plante ou se fige, et fait revenir les sessions sans que tu aies rien à faire.

## Installation

Il faut Python 3.9 ou plus récent, et Studio installé avec Vinegar et lancé au moins une fois. Rien d'autre à installer.

```sh
git clone https://github.com/youtsuhodev/studio-mcp-bridge.git
cd studio-mcp-bridge
./install.sh
claude mcp add -s user roblox-studio -- ~/.local/bin/studio-mcp-bridge
```

Pour les autres clients MCP :

```json
{ "mcpServers": { "roblox-studio": { "command": "/home/toi/.local/bin/studio-mcp-bridge" } } }
```

Ouvre ensuite une place dans Studio et vérifie que son serveur MCP est activé dans les réglages de l'Assistant.

## Utilisation

| Commande | Effet |
| --- | --- |
| `studio-mcp-bridge --ui` | Interface dans le navigateur |
| `studio-mcp-bridge --status` | État détaillé (`--json` pour les scripts) |
| `studio-mcp-bridge --restart` | Redémarre ; les sessions ouvertes reviennent seules |
| `studio-mcp-bridge --stop` | Arrête jusqu'à `--start` ou une nouvelle session d'IA |

L'interface n'est accessible que depuis ton ordinateur et protégée par une clé aléatoire. Elle s'arrête environ 3 minutes après la fermeture de la page.

Les réglages, les limites connues et le développement sont décrits dans le [README anglais](README.md#settings).

Licence MIT. Sans lien avec Roblox ni Vinegar.
