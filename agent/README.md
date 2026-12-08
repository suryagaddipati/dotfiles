# rex-agent

A lightweight, general-purpose LLM agent built on the **Rex** agent harness.
Rex owns execution and orchestration (sessions, windows, blocks, events, status
reporting, iPhone/remote access); the LLM owns reasoning and tool selection.
This directory is the minimal custom code that connects them — a Python
stdlib implementation. No fetching agents, no LangChain, no provider SDKs.

## How it works

```
you ──▶ rex-agent ──▶ LLM API (OpenAI-compatible) ──▶ tool calls
                        │
                        ▼
               rex_client.py ──▶ `rex` CLI ──▶ Rex server
                                  (block.method, session.*, events)
```

- **reasoning**: straight `urllib` HTTP call to `/chat/completions`
- **tools**: discovered from `rex api list --json`; pruned to an allowlist
  (`agent/tools.py`); schema-driven; no hard-coded tool definitions
- **execution**: via the `rex` CLI (`rex api call`, `block.method`) so the
  agent inherits the Rex server's auth, session scoping and block lifecycle
- **status**: the agent writes OSC 7501 (Program Status Protocol) to stdout,
  so Rex shows it working/blocked/idle in the session picker and on iPhone
- **persistence**: `~/.local/share/rex-agent/<session>.json` (local only)

## Local file/shell tools

Besides the Rex *server* tools (`rex_*`) and block tools (`rex_block_*`), the agent
gets two local tools from `agent/local_tools.py`:

- `local_read(path)` — read a file (capped at 12KB). Credential-like paths are
  refused (`.ssh`, `.aws`, `.config/op`, `*.pem/*.key/*.p12/*.p8/*.tfstate`).
- `local_exec(command, cwd?)` — run a single command, no shell features.
  Allowed by default: `rg`, `grep`, `find`, `ls`, `tree`, `cat`, `head`, `tail`,
  `wc`, `stat`, `file`, `date`, `pwd`, `jq`, `which`, `type`, `readlink`, `du`, `df`,
  `git status/log/diff/show/blame/branch/rev-parse/ls-files`.
  Anything else requires `--allow-exec`.

Each command runs with a 10s cap, excluded from the environment the keys and
secrets (`*_KEY`, `*_TOKEN`, `*_SECRET`), and output capped at 12KB.

## Running with Inkling Mini (Tinker)

The `rex-agent` shell function (`bash_functions/rex-agent.bash`, sourced from
`.bashrc`) wires the agent up to the free Tinker-hosted model — the same
credential pattern as `fx` and `pi`:

```sh
rex-agent --session Onboarding --task "List the blocks in this session"
```

It exports:
- `REX_AGENT_BASE_URL=https://tinker.thinkingmachines.dev/services/tinker-prod/oai/api/v1`
- `REX_AGENT_MODEL=thinkingmachines/Inkling-2-Mini:peft:65536:free`
- `REX_AGENT_API_KEY` from `TINKER_API_KEY` / `TINKER_API_KEY_REF` (via 1Password when unset)

Override with `REX_AGENT_BASE_URL` / `REX_AGENT_MODEL` / `REX_AGENT_API_KEY`.
Note: a plain urllib/Python user agent is blocked by Cloudflare in front of
Tinker (HTTP 403, error 1010); `agent/llm.py` sends a non-default
`User-Agent` to work around it.

## Requirements

- `rex` on PATH with a running server (default `rex` CLI)
- Python 3.10+
- An OpenAI-compatible chat-completions endpoint

## Configuration (environment)

| Variable | Default | Purpose |
|---|---|---|
| `REX_AGENT_BASE_URL` | `https://api.openai.com/v1` | Endpoint base (include `/v1`) |
| `REX_AGENT_API_KEY` | — | Required. Never printed. |
| `REX_AGENT_MODEL` | `gpt-4o-mini` | Model name |
| `REX_AGENT_STATE_DIR` | `~/.local/share/rex-agent` | Conversation state location |

Example for a local OpenAI-compatible endpoint:

```sh
export REX_AGENT_BASE_URL="http://127.0.0.1:11434/v1"   # Ollama
export REX_AGENT_API_KEY="not-needed"
export REX_AGENT_MODEL="llama3.2"
```

## Usage

```sh
# from the repo root
rex do agent/launch.lua                     # launches in a new split of the current session
rex do agent/launch.lua REX_AGENT_TASK="list the blocks in this session"

# or run directly
cd agent
python3 rex_agent.py --session Onboarding --block-id block:… --task "git status"
python3 rex_agent.py --resume               # resume the saved conversation
python3 rex_agent.py                        # interactive REPL
```

`launch.lua` is a Rex script (`rex do`) that opens a terminal split running
the agent. It uses `rex.session.new_split` + `rex.layout.block` — the same
native API as `rex do tests.lua`.

Flags: `--session`, `--block-id`, `--model`, `--task`, `--resume`,
`--max-iterations`, `--timeout`, `--allow-destructive`.

### Guards

- The tool registry is the allowlist; anything not listed is unreachable.
- Destructive tools (`write`, block closes) require `--allow-destructive`.
- Result size is capped (`MAX_RESULT_BYTES`).
- The API key is never printed or included in tool results.

### What the MVP does NOT do yet

- No memory/skills, no subagents, no streaming output, no multi-session picking.
- `--resume` stores full conversation + capped tool outputs in plaintext at
  `~/.local/share/rex-agent/`; treat that file as sensitive. Delete it with
  `--clear` or by removing the file.

## Testing

```sh
cd agent
python3 tests/mock_llm.py &   # mock OpenAI-compatible endpoint
REX_AGENT_BASE_URL="http://127.0.0.1:<port>/v1" \
REX_AGENT_API_KEY="mock" \
REX_AGENT_MODEL="mock" \
REX_AGENT_STATE_DIR=/tmp/rex-agent-state \
python3 rex_agent.py --session Onboarding --block-id block:… --task "list the screen"
```

The mock returns a canned tool call first (`rex_block_format`), then a final
message — this exercises the full loop without secrets.
