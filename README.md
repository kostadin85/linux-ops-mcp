# linux-ops-mcp

An [MCP](https://modelcontextprotocol.io/) server that lets an AI agent diagnose a Linux host
(health, failed services, logs) and restart only the services you allow.

It works on any Linux host that runs systemd, physical or virtual. It is meant for second-line
support, where the agent needs eyes on the machine but should not get a root shell.

## Tools

| Tool | What it does | Changes the host |
| --- | --- | --- |
| `system_health` | CPU load, memory, root disk, temperatures, uptime (read from `/proc` and `/sys`) | no |
| `list_failed_services` | Units systemd reports as failed, with their count (0 on a healthy host) | no |
| `service_status(unit)` | Active/sub state, last result, exit status, restart count | no |
| `read_logs(unit, since, grep, lines)` | Recent journal entries for one unit, newest last | no |
| `restart_service(unit, reason)` | Restarts an allowlisted unit and returns its new status | **yes** |

Every tool carries MCP annotations (`readOnlyHint`, `destructiveHint`), so a client can ask for
confirmation before the one tool that changes state.

## Safety model

- **No shell, ever.** Commands are built as argument lists; nothing an agent sends is parsed by a shell.
- **Validated input.** Unit names must start with a letter or digit (so `-H` or `--all` cannot become an
  option), and `since` accepts only the time formats listed in the tool description.
- **Restart is opt-in.** Only units listed in `LINUX_OPS_RESTARTABLE` can be restarted, and only with a
  written `reason`. `sudo -n` never prompts, so a missing sudoers rule fails instead of hanging.
- **Audited.** Every restart attempt, successful or not, is appended to an audit log with its reason.
- **Small answers.** Logs are filtered and trimmed to the newest lines before they reach the model,
  because every character returned costs context.
- **Clear failures.** Expected errors (bad unit name, not allowlisted, no systemd) reach the agent as a
  readable tool error, so it can correct itself instead of guessing.

## Requirements

- A Linux host with systemd and Python 3.11+.
- To read the system journal, the user running the server must be in the `systemd-journal` (or `adm`) group:
  `sudo usermod -aG systemd-journal $USER`, then log in again.

## Install (on the Linux host)

```bash
git clone https://github.com/kostadin85/linux-ops-mcp.git
cd linux-ops-mcp
python3 -m venv .venv
.venv/bin/pip install -e .
```

## Connect it to Claude Code

On the host itself:

```bash
claude mcp add linux-ops -e LINUX_OPS_RESTARTABLE=demo-app -- ~/linux-ops-mcp/.venv/bin/linux-ops-mcp
```

From another machine, over SSH (the MCP stdio stream runs through `ssh`; use key-based login):

```bash
claude mcp add remote-host -- ssh <user>@<host> \
  env LINUX_OPS_RESTARTABLE=demo-app /home/<user>/linux-ops-mcp/.venv/bin/linux-ops-mcp
```

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `LINUX_OPS_RESTARTABLE` | empty (nothing restartable) | Comma-separated units the agent may restart, e.g. `demo-app,nginx` |
| `LINUX_OPS_AUDIT_LOG` | `~/.local/state/linux-ops-mcp/audit.log` | Where restart attempts are recorded |

Restarts also need a sudoers rule for exactly those units; see `examples/sudoers.d/linux-ops-mcp`.

## Demo: let the agent find a broken service

1. Install a service that fails on purpose: `sudo ./examples/install-demo.sh`
2. Ask the agent: *"demo-app on this host keeps failing. Find out why and tell me how to fix it."*
3. The intended path: `list_failed_services` → `service_status` → `read_logs`, where the journal shows
   a `FileNotFoundError` for `/etc/demo-app/config.json`.
4. Restore the config: `sudo install -D -m 0644 examples/demo-app/config.json /etc/demo-app/config.json`,
   then ask the agent to restart the service. It calls `restart_service` with a reason, and the audit
   log records it.

## Development

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"     # on Windows: .venv\Scripts\pip
.venv/bin/pytest
```

The unit tests replace system commands with a recording fake, so they run on any OS, and they drive
the tools through the SDK's in-process MCP client as well as directly. `tests/test_live_linux.py`
runs against real systemd and `/proc`; it is skipped off Linux and runs in CI on `ubuntu-latest`.

## License

MIT
