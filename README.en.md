<p align="center"><a href="README.md">🇷🇺 Русский</a> · 🇬🇧 English</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-22d3ee?style=flat-square"></a>
  <a href="https://agentskills.io"><img alt="Agent Skills format" src="https://img.shields.io/badge/format-Agent%20Skills-818cf8?style=flat-square"></a>
  <a href="CHANGELOG.md"><img alt="Version 1.2.4" src="https://img.shields.io/badge/version-1.2.4-fbbf24?style=flat-square"></a>
</p>

# Sharon Skills

Shared repository of agent skills. Each skill lives in `skills/<name>/` and is installable with the [skills](https://github.com/vercel-labs/skills) CLI when that directory contains a `SKILL.md`.

**Developed by:** Sharon Shalmiev and Miya · [shalmievsharon.ru](https://shalmievsharon.ru) · [skills catalog](https://ai.sharon-service.store/skills/) · [admin-dashboard page](https://ai.sharon-service.store/skills/admin-dashboard/) · [geo-ru page](https://ai.sharon-service.store/skills/geo-ru/)

Repository: [SwaTik91/sharon-skills](https://github.com/SwaTik91/sharon-skills). The [MIT](LICENSE) license stays at the root.

## Skills

| Skill | Status | Install |
| --- | --- | --- |
| [admin-dashboard-design](skills/admin-dashboard-design/SKILL.md) | Ready | `npx skills add SwaTik91/sharon-skills --skill admin-dashboard-design` |
| [geo-ru](skills/geo-ru/SKILL.md) | Ready, version 0.5.2 | `npx skills add SwaTik91/sharon-skills --skill geo-ru` |

## admin-dashboard-design

Teaches an agent to design and review admin panels, back offices, and operational dashboards: dense, with context on every number, safe mutations, and a browser check. The contract is [`SKILL.md`](skills/admin-dashboard-design/SKILL.md). The references are in [`references/`](skills/admin-dashboard-design/references).

<p align="center">
  <img src="assets/preview-dashboard.svg" alt="Admin screen composed from the skill rules" width="100%">
</p>

Requires Node.js 22.20+.

```bash
npx skills add SwaTik91/sharon-skills --skill admin-dashboard-design
```

The catalog now has two directories with a `SKILL.md`, so an install without `--skill` lists both and asks which one to add. GitHub redirects the previous repository name:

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
curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh -s -- --skill admin-dashboard-design
```

By default the script installs `admin-dashboard-design`. The script copies the folder for the chosen skill. Manually, unpack [`admin-dashboard-design.zip`](https://github.com/SwaTik91/sharon-skills/releases/latest) or the [skill page](https://ai.sharon-service.store/skills/admin-dashboard/) into `.cursor/skills/`, `.claude/skills/`, or `.agents/skills/`.

## geo-ru

Audits a Russian-language site for readiness to search and AI answers. Yandex and Alice AI come first. The index is readiness, not visibility. The skill text is Russian: [`SKILL.md`](skills/geo-ru/SKILL.md). Usage: [`skills/geo-ru/README.md`](skills/geo-ru/README.md). Specification: [`GEO-SKILL-SPEC.md`](skills/geo-ru/GEO-SKILL-SPEC.md).

```bash
npx skills add SwaTik91/sharon-skills --skill geo-ru
```

Without Node.js:

```bash
curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh -s -- --skill geo-ru
```

The script copies the whole `geo-ru` folder, including its scripts and block sub-skills. Both skills at once: `--skill all`. Manually, unpack [`geo-ru.zip`](https://github.com/SwaTik91/sharon-skills/releases/latest) or the [skill page](https://ai.sharon-service.store/skills/geo-ru/) into `.cursor/skills/`, `.claude/skills/`, or `.agents/skills/`.

## Layout

```text
sharon-skills/
├── skills/
│   ├── admin-dashboard-design/     # SKILL.md and references, installable
│   └── geo-ru/                     # SKILL.md, scripts and method, installable
├── assets/
├── install.sh
├── README.md · README.en.md
├── CHANGELOG.md · CONTRIBUTING.md
└── LICENSE
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Version history: [CHANGELOG.md](CHANGELOG.md).

[MIT](LICENSE) © 2026 Sharon Shalmiev and Miya.
