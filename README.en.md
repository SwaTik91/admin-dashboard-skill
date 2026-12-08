<p align="center"><a href="README.md">🇷🇺 Русский</a> · 🇬🇧 English</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-22d3ee?style=flat-square"></a>
  <a href="https://agentskills.io"><img alt="Agent Skills format" src="https://img.shields.io/badge/format-Agent%20Skills-818cf8?style=flat-square"></a>
  <a href="CHANGELOG.md"><img alt="Version 1.1.0" src="https://img.shields.io/badge/version-1.1.0-fbbf24?style=flat-square"></a>
</p>

# Sharon Skills

Shared repository of agent skills. Each skill lives in `skills/<name>/` and is installable with the [skills](https://github.com/vercel-labs/skills) CLI when that directory contains a `SKILL.md`.

**Developed by:** Sharon Shalmiev and Miya · [shalmievsharon.ru](https://shalmievsharon.ru) · [admin-dashboard page](https://ai.sharon-service.store/skills/admin-dashboard/)

Repository: [SwaTik91/sharon-skills](https://github.com/SwaTik91/sharon-skills). The [MIT](LICENSE) license stays at the root.

## Skills

| Skill | Status | Install |
| --- | --- | --- |
| [admin-dashboard-design](skills/admin-dashboard-design/SKILL.md) | Ready | `npx skills add SwaTik91/sharon-skills --skill admin-dashboard-design` |
| [geo-ru](skills/geo-ru/README.md) | Specification, in progress | Nothing to install: no code and no `SKILL.md` |

## admin-dashboard-design

Teaches an agent to design and review admin panels, back offices, and operational dashboards: dense, with context on every number, safe mutations, and a browser check. The contract is [`SKILL.md`](skills/admin-dashboard-design/SKILL.md). The references are in [`references/`](skills/admin-dashboard-design/references).

<p align="center">
  <img src="assets/preview-dashboard.svg" alt="Admin screen composed from the skill rules" width="100%">
</p>

Requires Node.js 22.20+.

```bash
npx skills add SwaTik91/sharon-skills --skill admin-dashboard-design
```

While this repository has a single directory with a `SKILL.md`, the same install without `--skill` selects `admin-dashboard-design`. GitHub redirects the previous repository name:

```bash
npx skills add SwaTik91/admin-dashboard-skill
```

Global install for one agent: `npx skills add SwaTik91/sharon-skills --skill admin-dashboard-design -g -a claude-code`.

Without Node.js:

```bash
curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh
```

```bash
curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh -s -- --global
curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh -s -- --agent cursor,claude
curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh -s -- --dir ./my/skills
```

The script copies only the `admin-dashboard-design` folder. Manually, unpack [`admin-dashboard-design.zip`](https://github.com/SwaTik91/sharon-skills/releases/latest) or the [skill page](https://ai.sharon-service.store/skills/admin-dashboard/) into `.cursor/skills/`, `.claude/skills/`, or `.agents/skills/`.

## geo-ru

Draft specification for a future skill that audits Russian-language sites for GEO. Yandex and Alice AI come first. There is no code and no `SKILL.md`, so the installer does not see this directory. Notes: [`skills/geo-ru/README.md`](skills/geo-ru/README.md). Text: [`GEO-SKILL-SPEC.md`](skills/geo-ru/GEO-SKILL-SPEC.md).

## Layout

```text
sharon-skills/
├── skills/
│   ├── admin-dashboard-design/     # SKILL.md and references, installable
│   └── geo-ru/                     # specification, no SKILL.md
├── assets/
├── install.sh
├── README.md · README.en.md
├── CHANGELOG.md · CONTRIBUTING.md
└── LICENSE
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Version history: [CHANGELOG.md](CHANGELOG.md).

[MIT](LICENSE) © 2026 Sharon Shalmiev and Miya.
