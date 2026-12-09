# geo-ru

Скилл GEO-аудита русскоязычного сайта. В приоритете Яндекс и Алиса AI. Индекс показывает готовность к поиску и ответам ИИ, а не видимость.

Версия скрипта `0.5.2`, правила `2026-12-08`. Авторы: Sharon Shalmiev and Miya · [shalmievsharon.ru](https://shalmievsharon.ru)

Репозиторий: [SwaTik91/sharon-skills](https://github.com/SwaTik91/sharon-skills). Лицензия MIT.

## Установка

```bash
npx skills add SwaTik91/sharon-skills --skill geo-ru
```

Без `--skill` установщик показывает оба скилла каталога и просит выбрать.

Без Node.js:

```bash
curl -fsSL https://raw.githubusercontent.com/SwaTik91/sharon-skills/main/install.sh | sh -s -- --skill geo-ru
```

`install.sh` копирует всю папку `geo-ru`. Параметр `--skill all` ставит оба скилла каталога.

Вручную: скачать `geo-ru.zip` из [релиза](https://github.com/SwaTik91/sharon-skills/releases/latest) или склонировать репозиторий и скопировать папку `skills/geo-ru` в каталог скиллов агента. Страница скилла: [ai.sharon-service.store/skills/geo-ru](https://ai.sharon-service.store/skills/geo-ru/).

Нужен Python 3.10 или новее. Сторонние пакеты и ключи не нужны.

## Запуск

Из каталога скилла:

```bash
python3 scripts/georu.py quick https://example.com
python3 scripts/georu.py audit https://example.com
python3 scripts/selfcheck.py
```

Отчёт появляется в `geo-ru-report/<хост>/<дата>/report.md`. Сайт только читается. Черновики правок лежат в `fixes/` и содержат `__ЗАПОЛНИТЬ__`: их не выкладывают, пока человек не заменит заглушки.

`--allow-private` нужен для закрытого стенда и для цели, которая сама является адресом из частной сети, loopback, link-local, метаданных или диапазона `198.18.0.0/15`. Если публичный домен из-за fake-ip прокси (Clash, sing-box и похожие) разрешается в `198.18.0.0/15`, аудит идёт без этого флага: в stderr пишется заметка `fake-ip proxy detected`, и проверка продолжается. Адреса `10/8`, `172.16/12`, `192.168/16`, `127/8`, `169.254/16`, `::1`, `fc00::/7` по-прежнему закрыты.

`--indexnow-key` нужен, если ключ IndexNow не указан в robots.txt, llms.txt или meta. Проверка читает `/{ключ}.txt` в корне: ответ 200, `text/plain`, тело равно ключу. Без найденного ключа находка информационная («не удалось проверить автоматически») и не снижает балл.

Как читать отчёт: [docs/how-to-read-report.md](docs/how-to-read-report.md). Методика: [docs/methodology.md](docs/methodology.md). Текст для агента: [SKILL.md](SKILL.md). Спецификация: [GEO-SKILL-SPEC.md](GEO-SKILL-SPEC.md).

## Проверка

```bash
python3 -m unittest discover -s tests -v
python3 scripts/selfcheck.py
```
