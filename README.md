<div align="center">

# 📊 Monitor do Sistema

**Um card flutuante, sempre visível, que mostra como está o seu computador em tempo real.**
CPU, placa de vídeo, memória, rede, disco, temperaturas e o uso do seu plano do **Claude Code**, no **Linux** e no **Windows**.

[![Build](https://github.com/alanazeredoguedes/system-monitor/actions/workflows/build.yml/badge.svg)](https://github.com/alanazeredoguedes/system-monitor/actions/workflows/build.yml)
[![Última versão](https://img.shields.io/github/v/release/alanazeredoguedes/system-monitor?label=vers%C3%A3o)](https://github.com/alanazeredoguedes/system-monitor/releases/latest)
![Plataformas](https://img.shields.io/badge/plataformas-Linux%20%7C%20Windows-blue)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Qt](https://img.shields.io/badge/Qt-PySide6-41CD52?logo=qt&logoColor=white)

<table>
  <tr>
    <td align="center" valign="top"><b>Modo curto</b><br><br><img src="docs/screenshot-curto.png" width="188" alt="Monitor do Sistema no modo curto"></td>
    <td align="center" valign="top"><b>Modo avançado</b><br><br><img src="docs/screenshot-avancado.png" width="556" alt="Monitor do Sistema no modo avançado, com o mouse sobre o card de CPU mostrando a caixinha 'no modo curto'"><br><sub>Com o mouse sobre um card aparece a caixinha <b>no modo curto</b>: escolha o que aparece no modo curto.</sub></td>
  </tr>
</table>

</div>

---

## ✨ Funcionalidades

- **Sempre à vista:** o card fica sobreposto às outras janelas, sem borda, fora da barra de tarefas e **sem roubar o foco** do que você está fazendo.
- **Dois modos**, alternados pelo botão **Ver avançado / Ver menos**:
  - **Curto:** CPU, GPU, memória, rede, disco e Claude, cada um com o valor atual (e um gráfico dos últimos
    60 segundos). **Você escolhe quais cards aparecem** (veja [Escolher os cards](#escolher-os-cards-do-modo-curto)).
  - **Avançado:** todos os cards, mais temperaturas, uso de cada thread do processador, detalhes da placa de
    vídeo (VRAM, consumo, clock, ventoinha), cache e swap, uso de cada disco, conta e plano do Claude Code e
    os **3 processos** que mais consomem. No rodapé: o atalho em uso, **Iniciar com o sistema** e **Sair**.
- **Uso do plano do Claude Code:** % usada da sessão (5 h) e da semana, com o horário de reinício, **sem
  gastar nenhum token** (veja [abaixo](#-uso-do-claude-code)).
- **Atalho global** para mostrar e esconder o card de qualquer lugar (padrão no Windows: **Ctrl + Page Up**).
  O modo avançado mostra qual é o atalho em uso (no Linux, lido do atalho `sysmon --toggle` configurado no GNOME).
- **Iniciar com o sistema:** uma caixinha no modo avançado (ou no menu da bandeja) liga ou desliga a abertura automática no login.
- **Ícone na bandeja** com o menu: mostrar/ocultar, ver avançado, iniciar com o sistema, sair.
- **Fácil de mover:** arraste com o mouse. Ao abrir, o card aparece no canto superior direito; durante o uso, lembra onde você deixou.
- **Cores que avisam:** verde, amarelo e vermelho conforme a carga, o uso ou a temperatura.
- **Leve e sem travar:** coleta a cada 1 segundo numa thread separada (a janela nunca espera a coleta) e só lê a lista de processos quando o modo avançado está aberto.

## ⬇️ Download

Baixe o executável pronto na [**página de Releases**](https://github.com/alanazeredoguedes/system-monitor/releases/latest):

| Sistema | Arquivo | Como usar |
|---|---|---|
| 🪟 **Windows** | [`sysmon.exe`](https://github.com/alanazeredoguedes/system-monitor/releases/latest/download/sysmon.exe) | Dê dois cliques. É um arquivo único, sem instalação. |
| 🐧 **Linux**, AppImage (arquivo único) | [`sysmon-x86_64.AppImage`](https://github.com/alanazeredoguedes/system-monitor/releases/latest/download/sysmon-x86_64.AppImage) | Dê permissão de execução e abra (veja abaixo). |
| 🐧 **Linux**, pasta (`.tar.gz`) | [`sysmon-linux-x86_64.tar.gz`](https://github.com/alanazeredoguedes/system-monitor/releases/latest/download/sysmon-linux-x86_64.tar.gz) | Extraia e execute `./sysmon/sysmon` (veja abaixo). |

### Linux

Os dois formatos precisam do `libxcb-cursor0` (usado pelo Qt), que no Ubuntu costuma já estar instalado:

```bash
sudo apt install libxcb-cursor0
```

**AppImage** (um arquivo só, não precisa extrair):

```bash
chmod +x sysmon-x86_64.AppImage
./sysmon-x86_64.AppImage
```

O AppImage precisa do FUSE para se montar. No Ubuntu 24.04 e no 22.04 o `fusermount` já vem instalado.
Se o seu sistema reclamar de `libfuse.so.2` (comum no Ubuntu 22.04 mais enxuto), instale com
`sudo apt install libfuse2` (no 24.04: `libfuse2t64`), ou rode sem FUSE com
`./sysmon-x86_64.AppImage --appimage-extract-and-run`.
Deixe o arquivo sempre no mesmo lugar: o início automático grava o caminho dele.

**Pasta `.tar.gz`** (abre mais rápido, bom para o atalho global):

```bash
tar -xzf sysmon-linux-x86_64.tar.gz
./sysmon/sysmon
```

Para ter o **atalho global**, abra *Configurações → Teclado → Atalhos personalizados* e crie um atalho
(por exemplo `Ctrl+Page Up`) com o comando `/caminho/para/sysmon/sysmon --toggle` (ou o caminho do AppImage).
Para **abrir com o sistema**, marque a caixinha no modo avançado.

> Se preferir, clone o repositório e rode `./install-linux.sh`, que configura o atalho, o início
> automático e a entrada no menu de aplicativos de uma vez (veja [Rodar a partir do código](#-rodar-a-partir-do-código)).

No Wayland o card roda via XWayland, que é o que permite ficar no topo e se posicionar. Para forçar o
Wayland nativo: `SYSMON_NATIVE=1`.

### Windows

1. Baixe o `sysmon.exe` e abra.
2. Na primeira vez o Windows pode mostrar o aviso *"O Windows protegeu o computador"*, porque o arquivo
   não é assinado digitalmente. Clique em **Mais informações → Executar assim mesmo**.
3. Para abrir junto com o Windows, marque **Iniciar com o sistema** no modo avançado (ou no menu da bandeja).

## ⌨️ Como usar

| Ação | Como |
|---|---|
| Mostrar / esconder o card | **Ctrl + Page Up** (padrão no Windows; no Linux é o atalho que você criar) |
| Mover | Arraste o card com o botão esquerdo |
| Alternar curto / avançado | Botão **Ver avançado** / **Ver menos** no rodapé do card |
| Escolher os cards do modo curto | No avançado, passe o mouse sobre o card e marque **no modo curto** |
| Ver o uso do Claude Code | Clique no card **CLAUDE** para ativar (uma vez só) |
| Iniciar com o sistema | Caixinha no modo avançado, ou menu da bandeja |
| Fechar o app | Botão **Sair** no modo avançado, ou menu da bandeja |

> No Windows, enquanto o app estiver aberto, o **Ctrl + Page Up** tem prioridade sobre o "trocar de aba"
> do navegador e do editor. Se isso atrapalhar, escolha outro atalho (veja abaixo).

### Escolher os cards do modo curto

No modo avançado, passe o mouse sobre qualquer card (CPU, GPU, Memória, Rede, Disco ou Claude): aparece a
caixinha **no modo curto** no canto dele. O que estiver marcado aparece no modo curto; o avançado sempre
mostra tudo. Na primeira vez vêm marcados CPU, GPU, Memória, Rede e Disco. A escolha fica salva, e pelo
menos um card fica sempre marcado.

<p align="center"><img src="docs/screenshot-escolher-cards.png" width="252" alt="Caixinha 'no modo curto' sobre o card de rede"></p>

### Linha de comando

```text
sysmon                    abre, ou alterna o card se o app já estiver rodando
sysmon --toggle           mostra / esconde
sysmon --show | --hide    mostra / esconde explicitamente
sysmon --advanced         alterna o modo avançado
sysmon --hidden           inicia sem mostrar o card
sysmon --quit             encerra o monitor
sysmon --autostart on|off liga / desliga o início automático
sysmon --claude on|off    liga / desliga a leitura do uso do Claude Code
sysmon --hotkey ctrl+alt+m   (Windows) usa outro atalho global
```

### Configuração

O app guarda posição, modo, atalho e os cards do modo curto em um arquivo simples:

- **Linux:** `~/.config/sysmon/config.json`
- **Windows:** `%APPDATA%\sysmon\config.json`

Para mudar o atalho do Windows de forma fixa, adicione `"hotkey": "ctrl+alt+m"` a esse arquivo. Formato:
modificadores (`ctrl`, `alt`, `shift`, `win`) + uma tecla (letra, número, `F1`…`F24`, `pageup`, `home`…).
Se algo der errado com o atalho, o log fica em `sysmon.log` na mesma pasta.

No Windows o card é desenhado 10% maior para ficar com o mesmo tamanho visual do Linux. Para ajustar,
defina a variável de ambiente `SYSMON_SCALE` (por exemplo `1.25` ou `1.0`).

## 🤖 Uso do Claude Code

O card **CLAUDE** mostra o quanto do seu plano você já usou, os mesmos números de
*claude.ai → Configurações → Uso*:

| Linha | O que é | Reinício |
|---|---|---|
| **Sessão** (5 h) | a janela de 5 horas | horário (ex.: `15:20`) |
| **Semanal** | a janela de 7 dias | dia e hora (ex.: `qui 3h`) |

No topo do card, **"há X min"** diz de quando é o número. No modo avançado aparecem também a conta logada
(e-mail), o plano e o botão de desativar.

### Ativar (uma vez só)

Clique no card **CLAUDE** (*"mostrar uso do plano · clique para ativar"*) ou rode `sysmon --claude on`.
Depois, mande qualquer mensagem no Claude Code: os números aparecem em poucos segundos. Não precisa
instalar mais nada: o script fica embutido no próprio app.

### Como funciona (custo zero)

O Claude Code já recebe esses números a cada resposta e os entrega à sua *statusLine*. Ao ativar, o
monitor:

1. grava um script pequeno na pasta dele (`%APPDATA%\sysmon` ou `~/.config/sysmon`): PowerShell no Windows, Python no Linux;
2. configura esse script como statusLine em `~/.claude/settings.json`, preservando o resto do arquivo
   (e guardando uma cópia em `settings.json.antes-do-sysmon`);
3. a cada resposta, o script grava os números num arquivo por terminal e mostra `Claude 5h 31% | 7d 17%`
   no rodapé do Claude Code;
4. o monitor lê esses arquivos a cada 5 segundos.

**Nenhuma chamada extra é feita à API** e o monitor nunca lê o seu token de login.

### Quando o número atualiza

- A cada resposta do Claude Code, não só no fim da tarefa: numa tarefa longa, cada passo atualiza.
- Vários terminais abertos alimentam o mesmo card; o monitor sempre fica com o número mais novo.
- Com o Claude Code parado, o número fica congelado (por isso o "há X min"). Uso feito em outros lugares
  (claude.ai, app do desktop) só aparece na próxima resposta do Claude Code.
- Quando a janela reinicia, o card mostra **0%** e **"reiniciou"** sozinho.

### Troca de conta

O card segue a conta logada no Claude Code. Sem login, mostra **"sem login no Claude Code"**. Ao logar em
outra conta, mostra só os dados dela: o último número conhecido, se ela já foi usada nesta máquina, ou
**"aguardando a 1ª resposta do Claude"**. Não precisa reativar nada. Dica: depois de trocar de conta, abra
um terminal novo do Claude Code.

### Requisitos e limites

- Plano **Pro, Max ou Ultra**: é para esses planos que o Claude Code envia os números. Em contas Team ou
  Enterprise o card pode ficar em "aguardando".
- **Linux:** o script usa o `python3` do sistema (já vem no Ubuntu, Fedora, Mint e similares).
- Se você já tem outra statusLine, o monitor **não** a substitui; o card avisa.
- Para desligar: **desativar** no modo avançado, ou `sysmon --claude off`.

## 🛠️ Rodar a partir do código

Testado com Python 3.12.

```bash
git clone https://github.com/alanazeredoguedes/system-monitor.git
cd system-monitor

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip ...
.venv/bin/python sysmon.py                       # Windows: .venv\Scripts\python sysmon.py
```

No Linux (GNOME), para instalar atalho, início automático e entrada no menu:

```bash
./install-linux.sh                               # atalho padrão: Ctrl+Page Up
SHORTCUT='<Super>m' ./install-linux.sh           # outro atalho
./install-linux.sh --uninstall
```

## 📦 Gerar o executável

O executável é gerado com o [PyInstaller](https://pyinstaller.org). Ele **não compila para outro sistema**:
o Linux é compilado no Linux e o Windows no Windows.

```bash
# Linux  ->  dist/sysmon/sysmon  e  dist/sysmon-linux-x86_64.tar.gz
./build.sh

# Linux, AppImage  ->  dist/sysmon-x86_64.AppImage  (rode o build.sh antes)
./build-appimage.sh

# Windows (PowerShell)  ->  dist\sysmon.exe
.\build.ps1
```

### Release automática (GitHub Actions)

O workflow [`build.yml`](.github/workflows/build.yml) faz tudo na nuvem, sem precisar de uma máquina Windows:

- **A cada commit na `main`:** roda os testes e compila Linux e Windows, só para conferir.
- **A cada tag `vX.Y.Z`:** compila os dois e publica uma **Release** com `sysmon.exe`, `sysmon-linux-x86_64.tar.gz` e `sysmon-x86_64.AppImage`.

O script `release.sh` faz isso por você: roda os testes, cria a tag e envia, pedindo confirmação a cada passo.

```bash
./release.sh 1.2.0
```

## ⚠️ Limitações conhecidas

- **GPU:** só placas **NVIDIA** (via NVML). Sem NVIDIA, o card mostra "NVIDIA não detectada".
- **Windows:**
  - não mostra a temperatura da CPU nem dos discos (o sistema não expõe isso sem drivers de terceiros);
  - a leitura e a escrita de disco aparecem como o total da máquina, não por partição.
- **Linux:** testado no Ubuntu com GNOME. O ícone na bandeja usa a extensão de indicadores que já vem ativa no Ubuntu.
- **Claude Code:** só atualiza quando o Claude Code responde, e só para planos Pro, Max e Ultra (veja [acima](#requisitos-e-limites)).

## 🧱 Estrutura do projeto

```text
sysmon.py            ponto de entrada
sysmon/
  cli.py             linha de comando e controle da instância em execução
  app.py             janela, coleta a cada 1 s, bandeja e atalho global
  ui.py              o card (desenho com QPainter)
  metrics.py         CPU, GPU, memória, rede, disco, temperaturas e processos
  claude_usage.py    uso do plano do Claude Code (scripts da statusLine, ativar/desativar, leitura)
  winhotkey.py       atalho global do Windows
  winprocs.py        leitura rápida de processos no Windows
  shortcut.py        nome das teclas do atalho exibido no card
  autostart.py       iniciar com o sistema (Linux e Windows)
  ipc.py, paths.py, log.py
packaging/           ícone e entrada de menu usados no AppImage
tests/               testes automatizados
legado/              versão original em GTK (somente Linux), mantida como referência
docs/                imagens deste README e o plano do card do Claude Code
```

Para rodar os testes:

```bash
.venv/bin/pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
```

No Windows (PowerShell): `.venv\Scripts\python -m pytest -q`.
