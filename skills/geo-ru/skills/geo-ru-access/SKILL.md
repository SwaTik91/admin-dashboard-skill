---
name: geo-ru-access
description: "Блок A: robots, группы Яндекса, sitemap, IndexNow, llms.txt."
license: MIT
metadata:
  author: Sharon Shalmiev and Miya
  repository: https://github.com/SwaTik91/sharon-skills
  version: "0.5.2"
---

# geo-ru-access

Блок A. Доступ ботов.

Скрипт читает robots.txt по RFC 9309: самый длинный путь побеждает, при равенстве побеждает Allow. Для YandexBot группа ищется так: точное имя, затем Yandex, затем `*`. Для YandexAdditional, YandexAdditionalBot и YandexFavicons группа `*` не применяется.

Находка A2-YANDEX-GROUP-SHADOWS-STAR — высокая, если группа Yandex затеняет запреты из `*`. A2-ADDITIONAL-IGNORES-STAR — низкая: у дополнительных роботов нет своей группы, и `*` на них не действует. A2-LATENT-RISK — информационная, если запрет есть только в `*` и отдельной группы Яндекса нет.

A7 (`llms.txt`) не поднимается выше низкой. A8 (блокировка на сервере) без отдельной пробы остаётся unverified и не входит в знаменатель.

IndexNow проверяется файлом `/{ключ}.txt` в корне: 200, `text/plain`, тело равно ключу. Ключ берётся из robots.txt, llms.txt, meta, ссылки на такой файл или флага `--indexnow-key`. Корень не перебирается. Если ключ не найден, GR-A6-INDEXNOW — заметка «не удалось проверить автоматически», без штрафа. Слово indexnow в HTML само по себе ключом не считается.

Оркестратор: `../../SKILL.md`. Запуск: `python3 scripts/georu.py`.
