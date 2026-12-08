# Contributing

Thanks for helping improve **Sharon Skills**. Ideas, fixes and real-world feedback are welcome.

Installable skills live in `skills/<name>/` and need a `SKILL.md`. Both `admin-dashboard-design` and `geo-ru` are installable. The geo-ru skill, its checks and its docs are written in Russian. Do not add a pipe-to-shell installer for geo-ru.

## Ways to help

- **Report a problem:** open an issue (bug report) when the skill gives bad guidance, contradicts itself, or fails to install.
- **Suggest a rule:** open an issue (feature request) with the operator problem it solves and an example screen.
- **Send a pull request:** fork, branch, change, open a PR.

## Guidelines for changes to the skill

- Keep `SKILL.md` short and decisive. Put detail in `skills/admin-dashboard-design/references/`.
- Rules must be framework-agnostic and testable ("a reviewer can say yes or no").
- No product names, private URLs, keys, or company-specific data.
- Keep the frontmatter valid: `name: admin-dashboard-design` (kebab-case, matches the folder) and a `description` that says when to use the skill.
- Update `CHANGELOG.md` under an `Unreleased` heading.
- Keep README.md (Russian) and README.en.md (English) in sync.

## Checking your change

```bash
# installer syntax
sh -n install.sh

# install into a throwaway folder from your local checkout
tar -czf /tmp/ads.tar.gz -C .. "$(basename "$PWD")"
mkdir /tmp/ads-test && cd /tmp/ads-test
ADS_ARCHIVE_URL=file:///tmp/ads.tar.gz sh /path/to/install.sh --agent agents
```

## License

By contributing you agree that your contribution is licensed under the MIT License.

Maintained by Sharon Shalmiev and Miya, https://shalmievsharon.ru
