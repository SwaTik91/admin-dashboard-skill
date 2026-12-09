<p align="center">🇷🇺 Русский · <a href="README.en.md">🇬🇧 English</a></p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-22d3ee?style=flat-square"></a>
  <a href="https://agentskills.io"><img alt="Agent Skills format" src="https://img.shields.io/badge/format-Agent%20Skills-818cf8?style=flat-square"></a>
  <a href="CHANGELOG.md"><img alt="Version 1.2.4" src="https://img.shields.io/badge/version-1.2.4-fbbf24?style=flat-square"></a>
</p>

# Sharon Skills

Общий репозиторий скиллов для агентов. Каждый скилл живёт в `skills/<имя>/` и ставится через CLI [skills](https://github.com/vercel-labs/skills), если в каталоге есть `SKILL.md`.

**Разработчик:** Sharon Shalmiev and Miya · [shalmievsharon.ru](https://shalmievsharon.ru) · [каталог скиллов](https://ai.sharon-service.store/skills/) · [страница admin-dashboard](https://ai.sharon-service.store/skills/admin-dashboard/) · [страница geo-ru](https://ai.sharon-service.store/skills/geo-ru/)

Репозиторий: [SwaTik91/sharon-skills](https://github.com/SwaTik91/sharon-skills). Лицензия [MIT](LICENSE) остаётся в корне.

## Скиллы

| Скилл | Статус | Установка |
| --- | --- | --- |
| [admin-dashboard-design](skills/admin-dashboard-design/SKILL.md) | Готов | `npx skills add SwaTik91/sharon-skills --skill admin-dashboard-design` |
| [geo-ru](skills/geo-ru/SKILL.md) | Готов, версия 0.5.2 | `npx skills add SwaTik91/sharon-skills --skill geo-ru` |

## admin-dashboard-design

Скилл учит агента проектировать и проверять админки, бэк-офисы и операционные дашборды: плотно, с контекстом у чисел, с безопасными действиями и проверкой в браузере. Правила — в [`SKILL.md`](skills/admin-dashboard-design/SKILL.md), справочники — в [`references/`](skills/admin-dashboard-design/references).

<p align="center">
  <img src="assets/preview-dashboard.ru.svg" alt="Макет админки по правилам скилла" width="100%">
</p>

Нужен Node.js 22.20+.

```bash
npx skills add SwaTik91/sharon-skills --skill admin-dashboard-design
```

В каталоге два скилла с `SKILL.md`, поэтому установка без `--skill` показывает оба и просит выбрать. Старое имя репозитория GitHub перенаправляет сюда:

```bash
npx skills add SwaTik91/admin-dashboard-skill
```

Глобально и в конкретный агент: `npx skills add SwaTik91/sharon-skills --skill admin-dashboard-design -g -a claude-code`.

Без Node.js:

```bash
curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh
```

```bash
curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh -s -- --global
curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh -s -- --agent cursor,claude
curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh -s -- --dir ./my/skills
curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh -s -- --skill admin-dashboard-design
```

По умолчанию скрипт ставит `admin-dashboard-design`. Скрипт копирует папку выбранного скилла. Вручную: архив [`admin-dashboard-design.zip`](https://github.com/SwaTik91/sharon-skills/releases/latest) или [страница скилла](https://ai.sharon-service.store/skills/admin-dashboard/) в `.cursor/skills/`, `.claude/skills/` или `.agents/skills/`.

## geo-ru

Скилл проверяет русскоязычный сайт: готов ли он к поиску и к ответам ИИ. В приоритете Яндекс и Алиса AI. Индекс — это готовность, не видимость. Правила: [`SKILL.md`](skills/geo-ru/SKILL.md). Как запускать скрипт: [`skills/geo-ru/README.md`](skills/geo-ru/README.md). Спецификация: [`GEO-SKILL-SPEC.md`](skills/geo-ru/GEO-SKILL-SPEC.md).

```bash
npx skills add SwaTik91/sharon-skills --skill geo-ru
```

Без Node.js:

```bash
curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh -s -- --skill geo-ru
```

Скрипт копирует всю папку `geo-ru`, вместе со скриптами и блочными под-скиллами. Оба скилла сразу: `--skill all`. Вручную: архив [`geo-ru.zip`](https://github.com/SwaTik91/sharon-skills/releases/latest) или [страница скилла](https://ai.sharon-service.store/skills/geo-ru/) в `.cursor/skills/`, `.claude/skills/` или `.agents/skills/`.

## Структура

```text
sharon-skills/
├── skills/
│   ├── admin-dashboard-design/     # SKILL.md и references, ставится
│   └── geo-ru/                     # SKILL.md, скрипты и методика, ставится
├── assets/
├── install.sh
├── README.md · README.en.md
├── CHANGELOG.md · CONTRIBUTING.md
└── LICENSE
```

## Участие

См. [CONTRIBUTING.md](CONTRIBUTING.md). История версий — [CHANGELOG.md](CHANGELOG.md).

Лицензия [MIT](LICENSE) © 2026 Sharon Shalmiev and Miya.
