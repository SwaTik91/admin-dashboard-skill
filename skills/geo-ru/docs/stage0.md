# Сверка фактов на 8 декабря 2026

Источник правил — `GEO-SKILL-SPEC.md`, раздел 2. Повторная вычитка страниц, которые отдают только оболочку на скриптах, не добавляла новых утверждений.

Зафиксировано в реестре `data/bots.yaml` (поле `checked_at: 2026-12-08`):

- Яндекс: YandexBot учитывает свою группу, группу Yandex и `*`. YandexAdditional и YandexAdditionalBot группу `*` не учитывают. YandexFavicons не участвует в оценке доступа.
- Googlebot ищет. Google-Extended — обучение, на поиск и AI Overviews эта группа не влияет.
- OAI-SearchBot и GPTBot читают robots, включая `*`. ChatGPT-User — запрос пользователя, не обходчик индекса.
- PerplexityBot читает robots. Perplexity-User — запрос пользователя.

Дополнительные имена (bingbot, Applebot, ClaudeBot, CCBot) лежат в реестре с важностью 1 и `in_score: false`, чтобы не качать блок A.

API Вордстата и Вебмастера не вызываются: скрипт их не оплачивает и ключ не хранит.
