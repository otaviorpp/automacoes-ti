# Automações de TI

[English](README.en.md)

Scripts pequenos para tarefas de infraestrutura que se repetem. Cada pasta resolve um problema e tem os seus testes. Python 3.12, sem instalar pacotes.

| Automação | O que resolve | Guia |
|---|---|---|
| [conferir-backup](conferir-backup/) | Descobrir que a cópia está velha, vazia ou quebrada antes de precisar dela | [Teste de restauração](https://github.com/otaviorpp/documentacao-ti/blob/main/backup/teste-de-restauracao.md) |
| [espaco-em-disco](espaco-em-disco/) | Disco que enche aos poucos e um dia para banco, backup e e-mail | [Disco cheio](https://github.com/otaviorpp/documentacao-ti/blob/main/servidores/disco-cheio.md) |
| [verificar-validade](verificar-validade/) | Site fora do ar porque o certificado ou o domínio venceu sem ninguém ver | [Queda de rede](https://github.com/otaviorpp/documentacao-ti/blob/main/rede/queda-de-rede.md) |

Todas saem com código 0 quando está tudo certo e 1 quando há problema. Assim funcionam em qualquer agendador e no [painel-de-rotinas](https://github.com/otaviorpp/painel-de-rotinas), que mostra as que falharam ou nem rodaram.

Desenvolvido com ajuda de IA (Claude Code).

Licença [MIT](LICENSE): pode usar e adaptar, mantendo o crédito.
