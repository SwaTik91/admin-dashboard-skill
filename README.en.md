<p align="center">
  <img src="assets/banner.svg" alt="Admin Dashboard Design, an agent skill" width="100%">
</p>

<p align="center"><a href="README.md">🇷🇺 Русский</a> · 🇬🇧 English</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-22d3ee?style=flat-square"></a>
  <a href="https://agentskills.io"><img alt="Agent Skills format" src="https://img.shields.io/badge/format-Agent%20Skills-818cf8?style=flat-square"></a>
  <img alt="Works with Cursor, Claude Code, Codex" src="https://img.shields.io/badge/works%20with-Cursor%20%C2%B7%20Claude%20Code%20%C2%B7%20Codex-0b0f17?style=flat-square">
  <img alt="Install: npx skills add" src="https://img.shields.io/badge/install-npx%20skills%20add-34d399?style=flat-square">
  <a href="CHANGELOG.md"><img alt="Version 1.0.0" src="https://img.shields.io/badge/version-1.0.0-fbbf24?style=flat-square"></a>
</p>

# Admin Dashboard Design: an agent skill

> Teaches your AI coding agent to design and review **admin panels, back offices and operational dashboards** the way strong product teams do: dense, honest, safe, and verified in a real browser.

**Developed by:** Sharon Shalmiev and Miya · [shalmievsharon.ru](https://shalmievsharon.ru) · [Skill page](https://ai.sharon-service.store/skills/admin-dashboard)

## Table of contents

- [What it is](#what-it-is)
- [Features](#features)
- [Quick install](#quick-install)
- [How to use](#how-to-use)
- [Preview](#preview)
- [Principles](#principles)
- [File structure](#file-structure)
- [Manual install](#manual-install)
- [FAQ](#faq)
- [Contributing and changes](#contributing-and-changes)
- [Authors and license](#authors-and-license)

## What it is

Agents write code well, but their admin screens often come out as "a landing page with a table": giant cards, gradients, numbers without context, dangerous buttons without confirmation. **Admin Dashboard Design** is a set of rules and references in the [Agent Skills](https://agentskills.io) format. Your agent picks it up on its own when you ask it to design, build, or review an admin screen.

It is framework-agnostic: React, Vue, Svelte, server templates or plain HTML. The rules cover decisions and behavior, not a library.

## Features

- 🎯 **Decisions first, columns second.** Every block answers an operator question and leads to an action.
- 🔢 **Numbers with context:** period comparison, threshold, definition, freshness, `tabular-nums`.
- 🧩 **Nine states per widget:** `loading`, `not_configured`, `empty`, `filtered_out`, `partial_period`, `stale`, `error`, `no_permission`, `ready`.
- 🔗 **The URL is the view.** Filters, sort, page, range and the open record live in the URL, so refresh, Back and shared links work.
- 📋 **Dense tables and a detail drawer**, with `/` and `Esc` shortcuts.
- 🛡️ **Safety and audit:** confirmation with a reason, audit row in the same transaction, idempotency keys, CSV formula-injection protection.
- 🎨 **Anti-slop rules:** dark by default, semantic variables, status = text + color + icon, lightweight SVG charts with a "view as table" toggle.
- ✅ **Browser QA gate:** 1440 and 390 px, dark and light, states, accessibility (`axe-core`), bundle budget.
- 📚 **Three references** in `references/`: widgets and states, anti-patterns, release checklist.

## Quick install

Any agent can install the skill with one command. Pick a way.

**Option 1. The [skills](https://github.com/vercel-labs/skills) CLI** (needs Node.js 22.20+):

```bash
npx skills add SwaTik91/admin-dashboard-skill
```

**Option 2. Shell script, no Node.js** (curl and tar):

```bash
curl -fsSL https://raw.githubusercontent.com/SwaTik91/admin-dashboard-skill/main/install.sh | sh
```

The script installs into the current project: `.cursor/skills/`, `.claude/skills/` or `.agents/skills/` (auto-detected from the folders that already exist; falls back to `.agents/skills/`).

Pass flags after `sh -s --`:

```bash
# global for your user (~/.cursor, ~/.claude, ~/.agents)
curl -fsSL https://raw.githubusercontent.com/SwaTik91/admin-dashboard-skill/main/install.sh | sh -s -- --global

# only selected agents: cursor, claude, agents or all
curl -fsSL https://raw.githubusercontent.com/SwaTik91/admin-dashboard-skill/main/install.sh | sh -s -- --agent cursor,claude

# any folder
curl -fsSL https://raw.githubusercontent.com/SwaTik91/admin-dashboard-skill/main/install.sh | sh -s -- --dir ./my/skills
```

With the `skills` CLI, use `-g` for a global install and `-a` to pick an agent, for example `npx skills add SwaTik91/admin-dashboard-skill -g -a claude-code`.

## How to use

After installing, just ask your agent. The skill activates from the task description.

```text
Design a "Payments" page for the admin: KPIs, chart, table, detail drawer.
Use the admin-dashboard-design skill.
```

```text
Review this admin screen with the admin-dashboard-design skill: what is redundant,
what is missing, which widget states are not implemented.
```

```text
Build a refund confirmation: what will happen, to which record, reason required,
audit row written in the same transaction.
```

```text
Run the browser QA gate from the skill: 1440 and 390 px, dark and light themes.
```

## Preview

A mock of the screen you get by following the skill: four KPIs with context, a chart with a dashed partial period, a dense table, and a detail drawer.

<p align="center">
  <img src="assets/preview-dashboard.svg" alt="Mock admin screen built to the skill's rules" width="100%">
</p>

## Principles

1. **Decisions before columns.** A block with no operator decision goes.
2. **Overview, then zoom and filter, then details on demand.**
3. **Every number carries context.**
4. **Each widget is its own mini-app** with the full set of states.
5. **The URL is the view.**
6. **Fixed shell, zero layout shift.**

Full rules: [`SKILL.md`](skills/admin-dashboard-design/SKILL.md) and [`references/`](skills/admin-dashboard-design/references).

## File structure

```text
admin-dashboard-skill/
├── skills/
│   └── admin-dashboard-design/
│       ├── SKILL.md                      # the skill contract
│       └── references/
│           ├── widgets-and-states.md     # widgets, KPIs, formats, 9 states
│           ├── anti-patterns.md          # what to reject in review
│           └── qa-checklist.md           # release checklist
├── assets/                               # banners and previews (RU and EN)
├── install.sh                            # one-command installer
├── README.md · README.en.md
├── CHANGELOG.md · CONTRIBUTING.md
└── LICENSE                               # MIT
```

## Manual install

1. Download `admin-dashboard-design.zip` from the [latest release](https://github.com/SwaTik91/admin-dashboard-skill/releases/latest) or from the [skill page](https://ai.sharon-service.store/skills/admin-dashboard).
2. Unzip the `admin-dashboard-design` folder into your agent's skills directory:

| Agent | Project | Global |
| --- | --- | --- |
| Cursor | `.cursor/skills/` | `~/.cursor/skills/` |
| Claude Code | `.claude/skills/` | `~/.claude/skills/` |
| Codex and others | `.agents/skills/` | `~/.agents/skills/` |

You should end up with `.../skills/admin-dashboard-design/SKILL.md`.

## FAQ

**Is it tied to a framework or component library?**
No. It describes decisions, states and behavior. You choose the stack.

**Is it for public sites or landing pages?**
No. The skill explicitly forbids marketing heroes in admin tools.

**Do I need a dark theme?**
Dark is the default, with a light theme on the same semantic variables. If your product is light-only, tell the agent.

**How do I update?** Run the install command again. With the CLI: `npx skills update`.

**How do I remove it?** Delete the `admin-dashboard-design` folder from the skills directory, or run `npx skills remove admin-dashboard-design`.

**Is `install.sh` safe?** It is short enough to read in a minute: it downloads the repository archive, copies the skill folder, and does nothing else. You can inspect it first: `curl -fsSL https://raw.githubusercontent.com/SwaTik91/admin-dashboard-skill/main/install.sh -o install.sh`.

## Contributing and changes

Ideas and fixes are welcome, see [CONTRIBUTING.md](CONTRIBUTING.md). Version history is in [CHANGELOG.md](CHANGELOG.md).

## Authors and license

Developed by **Sharon Shalmiev and Miya** · [shalmievsharon.ru](https://shalmievsharon.ru) · [skill page](https://ai.sharon-service.store/skills/admin-dashboard).

Licensed under [MIT](LICENSE), © 2026 Sharon Shalmiev and Miya.
