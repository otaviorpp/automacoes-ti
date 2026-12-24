# Espaço em disco

Disco cheio para banco, backup e e-mail de uma vez, e quase sempre dava para ver chegando. Este script confere o espaço livre e, se você deixar ele guardar as leituras, estima em quantos dias o disco enche.

```
python espaco_em_disco.py C:\ D:\ --min-livre 15 --historico leituras.jsonl
```

```
C:\: 212.4 GB livres de 476.0 GB (45%)
D:\: 310.0 GB livres de 1000.0 GB (31%), enche em cerca de 4 dias no ritmo atual
PROBLEMA: D:\: enche em cerca de 4.0 dias, o mínimo é 7
RESULTADO: com problema
```

No exemplo, o `D:` ainda tem 31% livre. Um aviso só por porcentagem não diria nada.

| Opção | Para que serve | Padrão |
|---|---|---|
| `--min-livre` | Mínimo livre, em % | 15 |
| `--min-gb` | Mínimo livre, em GB | 0 |
| `--min-dias` | Avisa se for encher antes disso | 7 |
| `--historico` | Arquivo onde guardar as leituras. Sem ele não há estimativa | não guarda |

Rode uma vez por dia. O que fazer quando ele avisa está no guia [Disco cheio](https://github.com/otaviorpp/documentacao-ti/blob/main/servidores/disco-cheio.md).

## Limites

- A estimativa é uma reta sobre os últimos 14 dias. Precisa de 3 leituras e pelo menos 1 dia entre a primeira e a última. Uma cópia grande feita ontem pode assustar à toa.
- No Linux, um disco pode ter espaço e mesmo assim não aceitar arquivos, por falta de inodes. Isso não é conferido: use `df -i`.
- O arquivo de histórico cresce uma linha por disco a cada execução, sem limpeza automática.
- Não aponta quais pastas ocupam mais.

## Testes

```
python -m unittest discover -s espaco-em-disco
```
