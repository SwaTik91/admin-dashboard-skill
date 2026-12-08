---
name: geo-ru-fix
description: "Черновики правок: llms.txt, robots, JSON-LD, сервер, брифы. Сайт не меняется."
license: MIT
metadata:
  author: Sharon Shalmiev and Miya
  repository: https://github.com/SwaTik91/sharon-skills
  version: "0.5.0"
---

# geo-ru-fix

Исправления.

`audit` пишет `fixes/`. Каждый файл начинается с пометки, что это черновик geo-ru и его надо прочитать перед выкладкой. Поля `__ЗАПОЛНИТЬ__` нельзя публиковать как есть.

В черновике robots запреты из `*` дублируются в группы Yandex, YandexAdditional и YandexAdditionalBot. Кириллицы в robots нет.

JSON-LD для главной, крошек, автора и FAQ собирается из видимых вопросов. Бриф тонкой страницы задаёт структуру и вопросы автору и не подменяет собой текст страницы.

Перед отдачей человеку перечитать fixes/README.md и список заглушек.

Оркестратор: `../../SKILL.md`. Запуск: `python3 scripts/georu.py`.
