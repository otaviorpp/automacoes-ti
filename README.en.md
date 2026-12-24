# IT automations

[Português](README.md)

Small scripts for infrastructure tasks that keep coming back. Each folder solves one problem and has its own tests. Python 3.12, no packages to install.

| Automation | What it solves |
|---|---|
| [conferir-backup](conferir-backup/) (backup check) | Finding out that a backup is old, empty or broken before you need it |
| [espaco-em-disco](espaco-em-disco/) (disk space) | Disks that fill up slowly and one day stop the database, the backup and the e-mail. Estimates how many days are left |
| [verificar-validade](verificar-validade/) (expiry check) | Websites that go down because a certificate or domain expired and nobody noticed |

```
python conferir-backup/conferir_backup.py /backup --padrao "*.zip" --max-horas 26
python espaco-em-disco/espaco_em_disco.py / --min-livre 15 --historico readings.jsonl
python verificar-validade/verificar_validade.py example.com
```

They all exit with code 0 when everything is fine and 1 when there is a problem, so they work with any scheduler and with [painel-de-rotinas](https://github.com/otaviorpp/painel-de-rotinas/blob/main/README.en.md), which shows the ones that failed or never ran.

Script output, options and the page of each script are in Portuguese.

## Limits

- The backup check does not replace a restore test: a file that opens can still hold wrong or incomplete data.
- The disk estimate is a straight line over the last 14 days and needs at least 3 readings.
- Some domain endings, such as `.io`, do not publish the expiry date.

Built with AI assistance (Claude Code). [MIT license](LICENSE).
