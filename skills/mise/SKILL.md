---
name: mise
description: Select, install, inspect, and locate tools with mise only when the project specifies no other workflow for the tool or task.
---

# mise quick reference

Check the project instructions, setup documentation, and configuration first. If the project specifies another way to install or run the relevant tool, follow that workflow. Otherwise, you can use mise.

Project requests live in `mise.toml`; personal defaults live in `~/.config/mise/config.toml`.

## See versions and paths

- `mise ls --current` shows tools selected in this directory.
- `mise which node` shows the executable path mise resolves here.
- `mise where node` shows the active Node.js installation directory.
- `mise ls` lists installed versions; `mise ls-remote node` lists available Node.js versions.

By default, tool installations are under `~/.local/share/mise/installs/`. Prefer `mise where <tool>` or `mise which <command>` over constructing paths manually.

## Select and install versions

- From a project root, `mise use <tool>@<version>` records that request in `mise.toml` and installs it. Use the same pattern for Node.js, Bun, pnpm, or another registered tool.
- `mise use --global <tool>@<version>` sets a personal default; a project setting takes precedence inside that project.
- `mise install` installs the tools requested by the current mise config.
- `mise exec -- node --version` runs Node.js through mise without shell activation.

Before choosing a project version, check its existing `mise.toml`, version files, or setup documentation. If `node --version` is unexpected, compare `mise which node` with `command -v node`. Check how the current shell activates mise before changing its configuration.
