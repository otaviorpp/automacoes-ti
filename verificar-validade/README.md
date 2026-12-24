# Verificar validade

Certificado vencido faz o navegador mostrar um alerta no lugar do site. Domínio vencido derruba o site e o e-mail juntos. Este script confere os dois com antecedência:

- **certificado HTTPS:** quando vence, se é do endereço certo e se o emissor é confiável;
- **domínio:** quando vence, se existe e se está suspenso, consultando o registro oficial.

```
python verificar_validade.py empresa.com.br loja.empresa.com.br:8443
python verificar_validade.py --arquivo sites.txt
```

```
github.com
  certificado: vence em 27/01/2027 (34 dias)
  domínio github.com: vence em 09/10/2028 (655 dias)
RESULTADO: tudo certo
```

O `sites.txt` tem um site por linha. O que vem depois de `#` é comentário.

| Opção | Para que serve | Padrão |
|---|---|---|
| `--arquivo` | Ler os sites de uma lista | |
| `--dias-certificado` | Avisar com menos de X dias | 14 |
| `--dias-dominio` | Avisar com menos de X dias | 30 |
| `--sem-dominio` | Conferir só o certificado, útil para sistema interno | |

Uma vez por dia basta. Se a rede falhar na hora da consulta, isso conta como problema: não conseguir conferir não é o mesmo que estar tudo certo.

## O que ele não garante

- **Alguns finais de domínio não informam o vencimento**, como `.io`. Aparece um AVISO, que não conta como problema. Confira no painel de quem vendeu.
- **O registro pode mostrar a renovação antes de ela ser paga.** Em finais como `.com`, a data pode avançar sozinha no vencimento. Por isso vale o aviso com antecedência, e não a data vista depois.
- Confere a partir do computador onde roda. Um firewall ou antivírus que inspeciona HTTPS pode mostrar o certificado dele no lugar do verdadeiro.
- Só confere conexão que já começa segura, como HTTPS. Servidor de e-mail que muda para seguro no meio da conversa (STARTTLS) fica de fora.
- Não confere se o certificado foi revogado.

## Testes

```
python -m unittest discover -s verificar-validade
```
