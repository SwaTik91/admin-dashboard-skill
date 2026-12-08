"""geo-ru: аудит готовности русскоязычного сайта к поиску и ответам ИИ.

Скрипты только читают сайт и пишут файлы в выходную папку.
Сеть — хост аудита, список профилей и API Wikidata / MediaWiki.
"""

__version__ = "0.5.2"
RULES_VERSION = "2026-12-08"
USER_AGENT = (
    "geo-ru-audit/"
    + __version__
    + " (+https://github.com/SwaTik91/sharon-skills)"
)
REPO_URL = "https://github.com/SwaTik91/sharon-skills"
