---
name: geo-ru-schema
description: "Блок E: JSON-LD, HowTo, FAQ, хлебные крошки, автор."
license: MIT
metadata:
  author: Sharon Shalmiev and Miya
  repository: https://github.com/SwaTik91/sharon-skills
  version: "0.5.0"
---

# geo-ru-schema

Блок E. Разметка.

HowTo остаётся допустимым типом. Расширенный результат Google по нему снят, и это не штраф. Имя шага вида «Шаг N» — низкая находка. Число шагов в разметке и в видимом списке должно совпадать: расхождение — средняя находка.

FAQPage не обещает расширенный результат Google для обычного сайта. QAPage — одна страница с одним вопросом, это не замена FAQPage.

На главной ожидаются Organization и WebSite. Крошки — BreadcrumbList с name, url и числовым position.

Оркестратор: `../../SKILL.md`. Запуск: `python3 scripts/georu.py`.
