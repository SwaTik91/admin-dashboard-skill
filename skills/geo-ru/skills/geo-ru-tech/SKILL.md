---
name: geo-ru-tech
description: "Блок B: кодировка, редиректы, canonical, заголовки, скорость."
license: MIT
metadata:
  author: Sharon Shalmiev and Miya
  repository: https://github.com/SwaTik91/sharon-skills
  version: "0.5.2"
---

# geo-ru-tech

Блок B. Техническая база.

Порядок кодировки: BOM, charset в Content-Type, meta в первых 4096 байтах, строгий UTF-8, затем cp1251, koi8-r или cp866, если доля кириллицы и частотность букв достаточны. Нет charset в заголовке — находка GR-B1-02, серьёзность средняя, даже если meta charset есть.

Цепочка редиректов сохраняется. Canonical сверяется и с запрошенным URL, и с конечным. Адрес в sitemap без слэша, который сервер ведёт на адрес со слэшем, а canonical остаётся без слэша, — расхождение.

Заголовки безопасности и Cache-Control, og:image, мусорные параметры (utm, ysclid) отмечаются отдельно. Content-Security-Policy-Report-Only даёт половину балла за этот заголовок: в находке GR-B6-HEADERS написано, что режим report-only, и что исполняемый Content-Security-Policy даёт оставшийся балл. Скрипт не меняет сервер: в fixes/server только черновик.

Оркестратор: `../../SKILL.md`. Запуск: `python3 scripts/georu.py`.
