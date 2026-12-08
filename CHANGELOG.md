# Changelog

All notable changes to this project are documented here. Format based on [Keep a Changelog](https://keepachangelog.com/), versions follow [SemVer](https://semver.org/).

## [1.1.0] - 2026-12-08

### Changed
- The repository is the shared Sharon Skills catalog. Installable skills live in `skills/<name>/`. `admin-dashboard-design` was already at `skills/admin-dashboard-design/` in 1.0.0, so that history is unchanged.
- Repository links in the README, this changelog, `SKILL.md`, and `install.sh` point at `SwaTik91/sharon-skills`.
- `npx skills add SwaTik91/sharon-skills --skill admin-dashboard-design` installs the ready skill. `npx skills add SwaTik91/admin-dashboard-skill` still selects it while it is the only `SKILL.md` in the tree; GitHub redirects the previous repository name.

### Added
- `skills/geo-ru/GEO-SKILL-SPEC.md`: draft specification (0.1) for a future `geo-ru` skill, a GEO audit of Russian-language sites with Yandex and Alice AI first.
- `skills/geo-ru/README.md`: draft status. No code and no `SKILL.md`, so there is nothing to install and the skills CLI does not pick the directory up.

## [1.0.0] - 2026-12-07

### Added
- `admin-dashboard-design` skill: principles, visual and anti-slop rules, operator ergonomics, safety and audit, browser QA gate.
- References: `widgets-and-states.md`, `anti-patterns.md`, `qa-checklist.md`.
- `install.sh` one-command installer (project or `--global`, Cursor, Claude Code, `.agents`).
- Compatibility with `npx skills add SwaTik91/admin-dashboard-skill`.
- README in Russian and English, banner and preview mock, MIT license.

Developed by Sharon Shalmiev and Miya, https://shalmievsharon.ru
