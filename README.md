<p align="center">
  <img src="assets/banner.ru.svg" alt="Admin Dashboard Design — скилл для агентов" width="100%">
</p>

<p align="center">🇷🇺 Русский · <a href="README.en.md">🇬🇧 English</a></p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-22d3ee?style=flat-square"></a>
  <a href="https://agentskills.io"><img alt="Agent Skills format" src="https://img.shields.io/badge/format-Agent%20Skills-818cf8?style=flat-square"></a>
  <img alt="Works with Cursor, Claude Code, Codex" src="https://img.shields.io/badge/works%20with-Cursor%20%C2%B7%20Claude%20Code%20%C2%B7%20Codex-0b0f17?style=flat-square">
  <img alt="Install: npx skills add" src="https://img.shields.io/badge/install-npx%20skills%20add-34d399?style=flat-square">
  <a href="CHANGELOG.md"><img alt="Version 1.0.0" src="https://img.shields.io/badge/version-1.0.0-fbbf24?style=flat-square"></a>
</p>

# Admin Dashboard Design — скилл для агентов

> Скилл учит вашего ИИ-агента проектировать и проверять **админки, бэк-офисы и операционные дашборды** так, как это делают сильные продуктовые команды: плотно, честно, безопасно и с проверкой в браузере.

**Разработчик:** Sharon Shalmiev and Miya · [shalmievsharon.ru](https://shalmievsharon.ru) · [Страница скилла](https://ai.sharon-service.store/skills/admin-dashboard)

## Оглавление

- [Что это](#что-это)
- [Возможности](#возможности)
- [Быстрая установка](#быстрая-установка)
- [Как использовать](#как-использовать)
- [Превью](#превью)
- [Принципы](#принципы)
- [Структура файлов](#структура-файлов)
- [Ручная установка](#ручная-установка)
- [FAQ](#faq)
- [Участие и изменения](#участие-и-изменения)
- [Авторы и лицензия](#авторы-и-лицензия)

## Что это

Агенты отлично пишут код, но админки у них часто выходят «лендингами с таблицей»: огромные карточки, градиенты, числа без контекста, опасные кнопки без подтверждения. **Admin Dashboard Design** — это набор правил и справочников в формате [Agent Skills](https://agentskills.io). Агент подхватывает его сам, когда вы просите спроектировать, собрать или отревьюить админку.

Скилл не привязан к фреймворку: React, Vue, Svelte, серверные шаблоны или чистый HTML — правила про решения и поведение, а не про библиотеку.

## Возможности

- 🎯 **Сначала решение, потом колонки.** Каждый блок отвечает на вопрос оператора и ведёт к действию.
- 🔢 **Числа с контекстом:** сравнение с периодом, порог, определение, свежесть данных, `tabular-nums`.
- 🧩 **Девять состояний каждого виджета:** `loading`, `not_configured`, `empty`, `filtered_out`, `partial_period`, `stale`, `error`, `no_permission`, `ready`.
- 🔗 **URL = вид.** Фильтры, сортировка, страница, диапазон и открытая запись живут в адресе: обновление, «Назад» и ссылка работают.
- 📋 **Плотные таблицы и боковая панель** с деталями, горячие клавиши `/` и `Esc`.
- 🛡️ **Безопасность и аудит:** подтверждение с причиной, аудит в одной транзакции с изменением, идемпотентность, защита CSV от формул.
- 🎨 **Анти-«слоп» правила:** тёмная тема по умолчанию, семантические переменные, статус = текст + цвет + иконка, лёгкие SVG-графики с переключателем «как таблица».
- ✅ **Проверка в браузере:** 1440 и 390 px, тёмная и светлая темы, состояния, доступность (`axe-core`), бюджет бандла.
- 📚 **Три справочника** в `references/`: виджеты и состояния, анти-паттерны, чек-лист релиза.

## Быстрая установка

Любой агент может поставить скилл одной командой. Выберите способ.

**Способ 1. CLI [skills](https://github.com/vercel-labs/skills)** (нужен Node.js 22.20+):

```bash
npx skills add SwaTik91/admin-dashboard-skill
```

**Способ 2. Скрипт без Node.js** (curl и tar):

```bash
curl -fsSL https://raw.githubusercontent.com/SwaTik91/admin-dashboard-skill/main/install.sh | sh
```

Скрипт кладёт скилл в текущий проект: в `.cursor/skills/`, `.claude/skills/` или `.agents/skills/` (определяет сам по существующим папкам; если ничего нет, использует `.agents/skills/`).

Флаги передаются после `sh -s --`:

```bash
# глобально для пользователя (~/.cursor, ~/.claude, ~/.agents)
curl -fsSL https://raw.githubusercontent.com/SwaTik91/admin-dashboard-skill/main/install.sh | sh -s -- --global

# только в выбранные агенты: cursor, claude, agents или all
curl -fsSL https://raw.githubusercontent.com/SwaTik91/admin-dashboard-skill/main/install.sh | sh -s -- --agent cursor,claude

# в произвольную папку
curl -fsSL https://raw.githubusercontent.com/SwaTik91/admin-dashboard-skill/main/install.sh | sh -s -- --dir ./my/skills
```

Для CLI `skills` глобальная установка делается флагом `-g`, а конкретный агент выбирается через `-a`, например `npx skills add SwaTik91/admin-dashboard-skill -g -a claude-code`.

## Как использовать

После установки просто попросите агента. Скилл подключится по описанию задачи.

```text
Спроектируй страницу «Платежи» для админки: KPI, график, таблица, боковая панель с деталями.
Используй скилл admin-dashboard-design.
```

```text
Отревьюй этот экран админки по скиллу admin-dashboard-design: что лишнее, чего не хватает,
какие состояния виджетов не реализованы.
```

```text
Сделай подтверждение возврата денег: что произойдёт, по какой записи, причина обязательна,
запись в аудит в той же транзакции.
```

```text
Прогони браузерную проверку экрана по чек-листу скилла: 1440 и 390 px, тёмная и светлая темы.
```

## Превью

Макет экрана, который получается по правилам скилла: четыре KPI с контекстом, график с пунктирным неполным периодом, плотная таблица, панель деталей справа.

<p align="center">
  <img src="assets/preview-dashboard.ru.svg" alt="Макет админки по правилам скилла" width="100%">
</p>

## Принципы

1. **Решения прежде колонок.** Блок без решения оператора удаляем.
2. **Обзор, затем фильтры, затем детали по запросу.**
3. **У каждого числа есть контекст.**
4. **Каждый виджет — мини-приложение** с полным набором состояний.
5. **URL — это вид.**
6. **Фиксированная оболочка, без сдвигов макета.**

Полные правила — в [`SKILL.md`](skills/admin-dashboard-design/SKILL.md) и [`references/`](skills/admin-dashboard-design/references).

## Структура файлов

```text
admin-dashboard-skill/
├── skills/
│   └── admin-dashboard-design/
│       ├── SKILL.md                      # правила и контракт скилла
│       └── references/
│           ├── widgets-and-states.md     # виджеты, KPI, форматы, 9 состояний
│           ├── anti-patterns.md          # что отклонять на ревью
│           └── qa-checklist.md           # чек-лист релиза
├── assets/                               # баннеры и превью (RU и EN)
├── install.sh                            # установка одной командой
├── README.md · README.en.md
├── CHANGELOG.md · CONTRIBUTING.md
└── LICENSE                               # MIT
```

## Ручная установка

1. Скачайте архив со [страницы релизов](https://github.com/SwaTik91/admin-dashboard-skill/releases/latest) (`admin-dashboard-design.zip`) или со [страницы скилла](https://ai.sharon-service.store/skills/admin-dashboard).
2. Распакуйте папку `admin-dashboard-design` в каталог скиллов вашего агента:

| Агент | В проекте | Глобально |
| --- | --- | --- |
| Cursor | `.cursor/skills/` | `~/.cursor/skills/` |
| Claude Code | `.claude/skills/` | `~/.claude/skills/` |
| Codex и другие | `.agents/skills/` | `~/.agents/skills/` |

В итоге должен получиться файл `.../skills/admin-dashboard-design/SKILL.md`.

## FAQ

**Это про конкретный фреймворк или библиотеку компонентов?**
Нет. Скилл описывает решения, состояния и поведение. Стек выбираете вы.

**Подойдёт для публичного сайта или лендинга?**
Нет, для этого есть другие инструменты. Скилл прямо запрещает маркетинговые герои в админках.

**Нужна ли тёмная тема?**
Она по умолчанию, вместе со светлой через те же семантические переменные. Если продукту нужна только светлая, скажите об этом агенту.

**Как обновить?** Повторите команду установки. Для CLI: `npx skills update`.

**Как удалить?** Удалите папку `admin-dashboard-design` из каталога скиллов или выполните `npx skills remove admin-dashboard-design`.

**Скрипт `install.sh` безопасен?** Он короткий и читается за минуту: скачивает архив репозитория, копирует папку скилла и больше ничего не делает. Можно сначала скачать и посмотреть: `curl -fsSL https://raw.githubusercontent.com/SwaTik91/admin-dashboard-skill/main/install.sh -o install.sh`.

## Участие и изменения

Идеи и правки приветствуются: см. [CONTRIBUTING.md](CONTRIBUTING.md). История версий — в [CHANGELOG.md](CHANGELOG.md).

## Авторы и лицензия

Разработчик: **Sharon Shalmiev and Miya** — [shalmievsharon.ru](https://shalmievsharon.ru) · [страница скилла](https://ai.sharon-service.store/skills/admin-dashboard).

Лицензия [MIT](LICENSE) © 2026 Sharon Shalmiev and Miya.
