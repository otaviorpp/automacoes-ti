# Conferir backup

O programa de backup pode terminar sem erro e mesmo assim deixar um arquivo vazio, cortado ou antigo. Este script olha a cópia mais nova de uma pasta e confere:

- **idade:** foi feita dentro do prazo;
- **tamanho:** não está vazia nem encolheu demais em relação à anterior;
- **conteúdo:** o arquivo abre e pode ser lido até o fim.

```
python conferir_backup.py E:\backup --padrao "*.zip" --max-horas 26
```

```
cópia mais nova: banco2.zip
idade: 0.0 h
tamanho: 0.00 MB
conteúdo: não abre: File is not a zip file
PROBLEMA: encolheu 100% em relação a banco.zip
PROBLEMA: não abre: File is not a zip file
RESULTADO: com problema
```

| Opção | Para que serve | Padrão |
|---|---|---|
| `--padrao` | Quais arquivos olhar | todos |
| `--max-horas` | Idade máxima | 26 |
| `--min-mb` | Tamanho mínimo | 0 |
| `--queda-max` | Queda aceita sobre a cópia anterior, em % | 50 |

Se a pasta guarda cópias de sistemas diferentes, use `--padrao` para separar. Sem isso, uma é comparada com a outra.

## O que ele não garante

- **Não substitui o teste de restauração.** Um arquivo que abre pode ter dados errados ou incompletos.
- O conteúdo só é conferido em `.zip`, `.gz`, `.tar.gz` e `.tgz`. Em `.tar` sem compactação, detecta arquivo cortado, mas não dado trocado. Nos outros formatos e em zip com senha, confere só idade e tamanho, e avisa.
- A idade vem da data de modificação do arquivo. Se a cópia foi movida por um programa que troca essa data, ela parece mais nova do que é.
- Lê o arquivo inteiro, então demora em cópias grandes. Rode depois que o backup terminar.

## Testes

```
python -m unittest discover -s conferir-backup
```
