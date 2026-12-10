# Card de uso do Claude Code no Monitor do Sistema

**Estado: v1 implementada em 2026-12-10.** Falta só a validação real (seção "Pendências").

## Objetivo

Mostrar no monitor a porcentagem usada do plano do Claude Code, com os mesmos números de
claude.ai > Configurações > Uso:

- **Sessão 5h** e **Semanal**: % usada (cor verde/amarelo/vermelho) e horário de reinício.
- Card do mesmo tamanho dos de Memória, Rede e Disco, sem gráfico.
- Modo avançado: sempre visível, com conta (e-mail) e plano na coluna da direita.
- Modo curto: aparece se marcado. No avançado, cada card mostra a caixinha "no modo curto" ao passar o
  mouse (config `short_tiles`; padrão: CPU, GPU, Memória, Rede e Disco, sem o Claude).

## Requisitos

- **Custo zero**: nenhuma chamada à API. Os fallbacks pagos ou não oficiais foram **descartados**
  (decisão do usuário): nada de `claude -p --model haiku` como no voice-ai, nada do endpoint
  `api/oauth/usage` (não oficial e exigiria ler o token de login).
- Independente do voice-ai.
- Vários terminais do Claude Code alimentam o mesmo card.
- Segue a conta logada: logout mostra "sem login"; troca de conta nunca mostra dado da conta anterior.
- O Windows não pode travar: a leitura roda na thread de coleta, nunca na da interface.

## Fonte: statusLine do Claude Code

O Claude Code roda o comando de `statusLine` a cada resposta e manda um JSON pelo stdin com
`rate_limits.five_hour` / `rate_limits.seven_day` (`used_percentage` de 0 a 100, `resets_at` em segundos
Unix). Doc: https://code.claude.com/docs/en/statusline

- Só vem para planos **Pro, Max e Ultra**, e só depois da primeira resposta da API na sessão.
  A conta desta máquina é `claude_pro` (verificado em 2026-12-10), então deve receber.
- Cada janela pode faltar sozinha; o Claude Code remove a janela quando o `resets_at` passa.
- O JSON **não** traz e-mail nem UUID da conta; só `session_id`.
- `refreshInterval` **não é usado**: ele só reexecuta o script com o último número que aquela sessão já
  tinha (não busca nada novo) e faria terminais parados reenviarem dado velho.

## Arquitetura (implementada)

```
Claude Code (qualquer terminal)
   └─ statusLine → sysmon-claude-statusline.ps1 (Windows) / .py (Linux)
        ├─ lê stdin; sem rate_limits → sai sem gravar
        ├─ acha a conta em ~/.claude.json (oauthAccount.accountUuid, por regex: rápido)
        ├─ grava <pasta do sysmon>/claude-usage/<session_id>.json (temp + rename)
        └─ imprime "Claude 5h 23% | 7d 41%" no rodapé do Claude Code

Monitor (thread de coleta, a cada 5 s; só relê arquivos cujo mtime mudou)
   ├─ conta logada AGORA: ~/.claude.json (e-mail, plano)
   ├─ filtra os arquivos de sessão dessa conta
   └─ por janela: maior resets_at (janela mais nova) e, dentro dela, a maior %
```

- Pasta do sysmon: `%APPDATA%\sysmon` (Windows) ou `~/.config/sysmon` (Linux). O script fica lá, gerado
  pelo app (não precisa empacotar arquivo extra no .exe nem no AppImage) e é atualizado ao abrir o app.
- `CLAUDE_CONFIG_DIR` é respeitado (settings.json e .claude.json).
- Arquivos de sessão com mais de 8 dias são apagados pelo monitor.

### Por que "um arquivo por sessão + maior %"

Com um arquivo só, o último terminal a gravar ganharia, e um terminal parado sobrescreveria o número
atual com um velho. Dentro de uma mesma janela o uso só sobe, e janelas novas têm `resets_at` pelo menos
5 h depois da anterior. Então "maior `resets_at`, depois maior %" sempre dá o número mais novo, sem lock.

### Troca de conta

O script grava a conta lida no momento. Se o número recebido é **idêntico** ao já gravado para aquela
sessão, mas a conta mudou, o Claude Code só está repetindo o dado antigo (ex.: troca de modo de permissão
num terminal velho): o script **não** regrava, e o dado continua marcado com a conta antiga. Número novo
= resposta nova = vale para a conta atual.

Resíduo aceito: se um terminal antigo fizer uma requisição ainda com o token da conta anterior depois da
troca, o número sai marcado com a conta nova. Some na próxima resposta de qualquer sessão da conta nova
(se a % dela for maior) ou quando a janela reiniciar.

### Regras de exibição

| Situação | Card |
|---|---|
| Claude Code não instalado (`~/.claude` ausente) | card oculto |
| Sem `oauthAccount` (logout) | "sem login no Claude Code" |
| statusLine desligada | "mostrar uso do plano · clique para ativar" |
| Outra statusLine já configurada | "statusLine já usada por outro script" (nada é alterado) |
| settings.json inválido | aviso; nada é alterado |
| Ligada, sem dado da conta atual | "aguardando a 1ª resposta do Claude" |
| Com dado | % + reinício por janela; "há X min" no topo |
| `resets_at` já passou | 0% e "reiniciou" |

### Ativação

Só por ação explícita: clique no card, "ativar" no modo avançado ou `sysmon --claude on`.
Lê o settings.json, mescla só a chave `statusLine` e grava (atômico). Na primeira vez guarda
`settings.json.antes-do-sysmon`. Nunca sobrescreve statusLine que não seja nossa. Desligar remove só a
nossa chave ("desativar" no avançado ou `sysmon --claude off`).

Comando gravado no Windows:
`powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "C:/Users/<você>/AppData/Roaming/sysmon/sysmon-claude-statusline.ps1"`
(cerca de 0,6 s por execução, por causa da inicialização do PowerShell). No Linux: `python3 ".../sysmon-claude-statusline.py"` (cerca de 0,1 s).

## Arquivos

- `sysmon/claude_usage.py`: scripts do statusLine (texto embutido), ativar/desativar, leitor `ClaudeUsage`.
- `sysmon/app.py`: leitura a cada 5 s na thread de coleta; clique de ativar/desativar.
- `sysmon/ui.py`: card CLAUDE, seção "CLAUDE CODE" no avançado, caixinha "no modo curto" em cada card.
- `sysmon/cli.py`: `--claude on|off`.
- `tests/test_basics.py`: escolha da janela, ativação preservando o settings.json, script real + troca de conta.

## Pendências

1. **Validação real**: ativar, mandar uma mensagem no Claude Code e conferir se o card bate com
   claude.ai > Configurações > Uso (formato dos números, decimais, as duas janelas).
2. Testar no Linux (script Python, AppImage).
3. Atualizar as capturas de tela do README.
4. Futuro, se aparecer uma statusLine do usuário: encadear (o nosso script chama o dele).
