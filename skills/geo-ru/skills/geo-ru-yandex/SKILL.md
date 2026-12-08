---
name: geo-ru-yandex
description: "Блок H: импорт выгрузки Вебмастера и Вордстата, без API."
license: MIT
metadata:
  author: Sharon Shalmiev and Miya
  repository: https://github.com/SwaTik91/sharon-skills
  version: "0.5.2"
---

# geo-ru-yandex

Блок H. Данные владельца.

Скрипт не вызывает API Яндекс Вебмастера и Вордстата: условия и цены этих API здесь не подтверждены, ключ не нужен и не читается.

`python3 scripts/georu.py yandex import файл.csv` только складывает выгрузку, которую принёс человек. Без этой выгрузки блок H не входит в индекс, вес перераспределяется, в шапке так и написано.

Долю страниц в поиске и «видимость сайта в Алисе AI» из интерфейса Вебмастера скрипт сам не снимает.

Оркестратор: `../../SKILL.md`. Запуск: `python3 scripts/georu.py`.
