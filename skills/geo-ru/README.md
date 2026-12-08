# geo-ru

Скилл GEO-аудита русскоязычного сайта. В приоритете Яндекс и Алиса AI. Индекс показывает готовность к поиску и ответам ИИ, а не видимость.

Версия скрипта `0.5.0`, правила `2026-12-08`. Авторы: Sharon Shalmiev and Miya · [shalmievsharon.ru](https://shalmievsharon.ru)

Репозиторий: [SwaTik91/sharon-skills](https://github.com/SwaTik91/sharon-skills). Лицензия MIT.

## Установка

```bash
npx skills add SwaTik91/sharon-skills --skill geo-ru
```

Без `--skill` установщик показывает оба скилла каталога и просит выбрать. `install.sh` в корне копирует только `admin-dashboard-design` и geo-ru не ставит.

Вручную: склонировать репозиторий и скопировать папку `skills/geo-ru` в каталог скиллов агента. Отдельного установщика через трубу в оболочку нет.

Нужен Python 3.10 или новее. Сторонние пакеты и ключи не нужны.

## Запуск

Из каталога скилла:

```bash
python3 scripts/georu.py quick https://example.com
python3 scripts/georu.py audit https://example.com
python3 scripts/selfcheck.py
```

Отчёт появляется в `geo-ru-report/<хост>/<дата>/report.md`. Сайт только читается. Черновики правок лежат в `fixes/` и содержат `__ЗАПОЛНИТЬ__`: их не выкладывают, пока человек не заменит заглушки.

Как читать отчёт: [docs/how-to-read-report.md](docs/how-to-read-report.md). Методика: [docs/methodology.md](docs/methodology.md). Текст для агента: [SKILL.md](SKILL.md). Спецификация: [GEO-SKILL-SPEC.md](GEO-SKILL-SPEC.md).

## Проверка

```bash
python3 -m unittest discover -s tests -v
python3 scripts/selfcheck.py
```
