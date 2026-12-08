---
name: geo-ru-access
description: "Блок A: robots, группы Яндекса, sitemap, IndexNow, llms.txt."
license: MIT
metadata:
  author: Sharon Shalmiev and Miya
  repository: https://github.com/SwaTik91/sharon-skills
  version: "0.5.0"
---

# geo-ru-access

Блок A. Доступ ботов.

Скрипт читает robots.txt по RFC 9309: самый длинный путь побеждает, при равенстве побеждает Allow. Для YandexBot группа ищется так: точное имя, затем Yandex, затем `*`. Для YandexAdditional, YandexAdditionalBot и YandexFavicons группа `*` не применяется.

Находка A2-YANDEX-GROUP-SHADOWS-STAR — высокая, если группа Yandex затеняет запреты из `*`. A2-ADDITIONAL-IGNORES-STAR — низкая: у дополнительных роботов нет своей группы, и `*` на них не действует. A2-LATENT-RISK — информационная, если запрет есть только в `*` и отдельной группы Яндекса нет.

A7 (`llms.txt`) не поднимается выше низкой. A8 (блокировка на сервере) без отдельной пробы остаётся unverified и не входит в знаменатель.

IndexNow-ключ скрипт не перебирает по корню. Если ключ не объявлен, проверка слабая.

Оркестратор: `../../SKILL.md`. Запуск: `python3 scripts/georu.py`.
