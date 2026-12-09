# Changelog

All notable changes to this project are documented here. Format based on [Keep a Changelog](https://keepachangelog.com/), versions follow [SemVer](https://semver.org/).

## [Unreleased]

## [1.2.4] - 2026-12-09

### Added
- Site pages for the skills on ai.sharon-service.store: the catalog https://ai.sharon-service.store/skills/ and the `geo-ru` page https://ai.sharon-service.store/skills/geo-ru/. The README (Russian and English) links to both, next to the existing `admin-dashboard` page.

### Changed
- `skills/geo-ru/README.md` describes `install.sh --skill geo-ru` and the `geo-ru.zip` release archive. It no longer says that `install.sh` cannot install `geo-ru`. The skill itself is unchanged, `geo-ru` stays at 0.5.2. `MANIFEST.sha256` is updated for the README.
- The repository homepage points at the catalog page.
- Release `v1.2.4` ships `admin-dashboard-design.zip` and `geo-ru.zip` again.

## [1.2.3] - 2026-12-09

### Added
- `install.sh` accepts `--skill <name>` (`-s`): `admin-dashboard-design`, `geo-ru`, or `all`. The default is still `admin-dashboard-design`, so existing one-line installs behave as before. `--skill geo-ru` copies the whole `geo-ru` folder.
- Release `v1.2.3` ships two archives, `admin-dashboard-design.zip` and `geo-ru.zip`, each with the skill folder at the root.

### Changed
- The repository description and topics on GitHub cover both skills, `admin-dashboard-design` and `geo-ru`.
- The README (Russian and English) documents `install.sh --skill` in the install sections of both skills.

## [1.2.2] - 2026-12-08

### Fixed
- `geo-ru` 0.5.2: IndexNow is checked as a root key file (`/{key}.txt`, 200, `text/plain`, body equals the key) discovered from robots.txt, llms.txt, a meta tag, a key file link, `keyLocation`, or `--indexnow-key`. If the key cannot be discovered, GR-A6-INDEXNOW is an informational note («не удалось проверить автоматически») and does not lower the score. The word `indexnow` in HTML is not treated as the key.
- GR-B6-HEADERS gives partial credit for `Content-Security-Policy-Report-Only` and says that switching the header to enforcing mode earns the rest.
- GR-E3-STEP-COUNT compares HowTo steps with the numbered list that matches them. Several unrelated numbered lists are not a mismatch.

## [1.2.1] - 2026-12-08

### Fixed
- `geo-ru` 0.5.1: a public hostname that resolves into `198.18.0.0/15` is treated as a fake-ip proxy (Clash, sing-box, and similar). The audit logs a note and continues. `--allow-private` is still required for real private, loopback, link-local, and metadata addresses (`10/8`, `172.16/12`, `192.168/16`, `127/8`, `169.254/16`, `::1`, `fc00::/7`, and the rest), and for a target that is itself an address in `198.18.0.0/15`.

## [1.2.0] - 2026-12-08

### Added
- `geo-ru` 0.5.0: installable skill for a Russian-language GEO audit (Yandex and Alice AI first). `SKILL.md`, block sub-skills, stdlib auditor `scripts/georu.py`, offline tests, and `selfcheck`.
- Root catalog lists both skills. Install with `npx skills add SwaTik91/sharon-skills --skill geo-ru` or `--skill admin-dashboard-design`.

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
