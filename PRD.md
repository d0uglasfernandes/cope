# PRD — Cope (overlay de counter-strafe para replays de CS2)

Data: 2026-12-07 · Status: v1 implementada — fases 1 a 4 validadas pelo usuário · Uso: pessoal

## 1. Contexto

Inspirado no vídeo "Everyone said CS:GO was better, so I checked" (canal HOUNGOUNGAGNE, https://www.youtube.com/watch?v=lOjRrB1JeLc), que apresenta a ferramenta COPE: ao rever uma demo, mostra em tempo real os inputs e a velocidade do jogador, revelando se cada tiro foi disparado dentro ou fora do limite de precisão.

Regra de jogo central: um tiro é **preciso** quando a velocidade horizontal do jogador está **abaixo de 34% da velocidade máxima da arma em mão**. Ex.: Desert Eagle 230 u/s → limite ~78 u/s. Acima disso, o spread cresce rapidamente.

Fenômeno a visualizar ("tag"): ao levar dano, o jogador é desacelerado. Isso pode jogá-lo abaixo do limite sem que ele tenha feito counter-strafe.

## 2. Objetivo

Ao assistir uma demo Premier no próprio CS2, ver sobreposto ao jogo, sincronizado com o tick exibido e com o jogador espectado:
- se cada tiro foi preciso ou impreciso por movimento;
- como a velocidade evoluiu em torno do tiro;
- quais teclas estavam pressionadas;
- quando o jogador levou dano (tag).

## 3. Escopo da v1

### Dentro
1. **Gráfico de velocidade** rolando numa janela de ±2 s em torno do tick atual, com linha horizontal no limite de 34% da arma em mão. A linha muda quando a arma muda.
2. **Indicador numérico**: velocidade atual (u/s) e, quando acima do limite, `MOVING · N over limit`.
3. **Teclas**: W, A, S, D, WALK (Shift), DUCK (Ctrl), JUMP (Space) e botões do mouse M1/M2 (props `FIRE`/`RIGHTCLICK`), acesas conforme o input do tick.
4. **Marcadores de tiro** no gráfico: verde = preciso, vermelho = impreciso.
5. **Marcador de tag**: evento `player_hurt` em que o jogador espectado é a vítima.
6. **Armas**: rifles (AK-47, M4A4, M4A1-S, Galil AR, FAMAS, SG 553, AUG) e Desert Eagle.

Adicionado durante a fase 3, a pedido do usuário:
7. **Tooltip no gráfico**: ao passar o mouse, mostra a velocidade no ponto; perto de tiro/tag (±4 ticks) gruda no evento e mostra status, velocidade, limite ou dano.
8. **Clique no gráfico navega a demo**: envia `demo_gototick N` ao CS2 via netcon (ver §4/§5).
9. **Overlay arrastável** (posição não persiste entre execuções).
10. **Visual** inspirado na ferramenta COPE do vídeo: teclado flutuante, status à direita (arma · limite, `✕ MOVING`, número grande, barra com marca do limite), linha laranja acima do limite, eixo em ticks da demo.

### Fora (pós-v1)
- Visualizador do círculo de spread.
- Análise em lote (% de balas imprecisas por jogador, primeira bala do duelo, etc.).
- Suporte a demos de CS:GO.
- AWP/Scout e outras armas (regra scoped/unscoped diferente).
- Controles de replay próprios (o CS2 já oferece) — exceto o clique no gráfico para ir a um tick (item 8).
- Demos Faceit (compactadas).

## 4. Decisões de arquitetura

| Tema | Decisão | Motivo |
|---|---|---|
| Linguagem | Python 3.11 em venv | `demoparser2` é nativo Python/Rust; 3.14 (padrão da máquina) pode não ter wheels |
| Parse de demo | `demoparser2`, com cache `.parquet` ao lado do `.dem` | Parse prévio, reabertura instantânea |
| Sincronização | Leitura de memória do `cs2.exe` via `pymem` — tick atual, jogador espectado e steamids dos jogadores (validação) | Escolha do usuário. Netcon e OCR foram descartados como plano B **para leitura**; insistir em memória |
| Comandos ao CS2 | Netcon (`-netconport 2121`), TCP local, só **envio** (`demo_gototick`) | Aprovado pelo usuário na fase 3 para o clique-navega; sem `-netconport` o resto funciona |
| Validação da demo | Steamids dos controllers na memória ⊆ steamids do parse | Substitui "mapa + tick máximo": sem offsets novos e distingue partidas no mesmo mapa |
| Atalhos F8/F9 | `GetAsyncKeyState` (polling 30 ms) | Não consome a tecla, o CS2 continua recebendo |
| Dados por tick | Vêm todos do `.dem` (velocidade, botões, arma, tiros, dano) | Estável entre patches; minimiza dependência de offsets |
| Offsets | `offsets.json` local + script `update_offsets.py` que baixa do repositório público `cs2-dumper` | Simples; sem pattern scanning na v1 |
| UI | `PySide6` + `pyqtgraph` | Janela transparente, topmost; recebe mouse (arrastar/tooltip/clique) sem roubar foco do CS2 (`WindowDoesNotAcceptFocus`) |
| Seleção da demo | Manual na janela de controle (padrão: pasta `replays` do CS2) | Evita mais offsets de memória |
| Versionamento | **Sem git** | Decisão do usuário |

## 5. Segurança (requisito obrigatório)

- O CS2 deve rodar com a launch option **`-insecure`** (VAC não carrega) sempre que a ferramenta for usada.
- A ferramenta **verifica a linha de comando do processo `cs2.exe`** e **recusa anexar** se `-insecure` não estiver presente, com mensagem clara.
- Nenhuma escrita em memória, nenhuma injeção. Somente leitura (tick, espectado, steamids).
- Comandos ao CS2 só pelo netcon (`-netconport`), recurso oficial do console do jogo.
- Para jogar Premier, reabrir o CS2 sem a flag.

## 6. Fluxo do usuário

1. Abrir o CS2 com `-insecure -netconport 2121`, em janela sem borda.
2. Rodar `.venv\Scripts\python cope.py` e escolher o `.dem` na janela de controle (padrão: `replays`, mais recente primeiro).
3. O Cope faz parse (ou usa o cache) e mostra `pronto — rode no console do CS2: playdemo replays/<arquivo>`.
4. O usuário roda a demo no CS2.
5. O Cope anexa ao processo (re-anexa sozinho se o CS2 fechar e reabrir) e **valida** que os jogadores na memória são os do parse. Se não forem: "DEMO ERRADA", sem overlay.
6. O overlay aparece e acompanha tick e espectado.

## 7. Layout e controles

- Painel **inferior central**, 880×330 px, 110 px acima da borda do CS2 (livra a barra do replay):
  - teclado flutuante acima da faixa escura semitransparente;
  - status e velocidade à direita;
  - gráfico embaixo, ocupando a largura.
- O overlay acompanha a posição e o tamanho da janela do CS2 e some se ela for minimizada ou fechada. Arrastável; o deslocamento é mantido enquanto roda.
- Atalhos globais:
  - `F8`: mostrar/esconder o overlay;
  - `F9`: alternar entre "seguir o espectado" e "jogador fixo".
- Janela de controle separada (`cope.py`, normal, fora do jogo): escolha da demo, status de anexação/validação, jogador fixo, mostrar overlay. Fechá-la encerra tudo.

## 8. Ambiente

- CS2: `D:\SteamLibrary\steamapps\common\Counter-Strike Global Offensive`
- Demos: `...\game\csgo\replays\` (já existe uma: `match730_003857583056529391910_0488401243_202.dem`)
- Monitor 1920×1080, CS2 em janela sem borda.
- Projeto: `G:\Douglas\Projetos\Cope\`
- Python disponível: 3.14 (padrão) e 3.11 → usar 3.11.

## 9. Fases e critérios de pronto

| Fase | Entrega | Critério de pronto | Status |
|---|---|---|---|
| 1. Parse | `parse_demo.py`: lista, por tiro: tick, jogador, arma, velocidade, limite, preciso/impreciso | Números conferidos manualmente num duelo conhecido | ✅ |
| 2. Memória | `cs2mem.py` + `update_offsets.py`: offsets do cs2-dumper bastaram (sem varredura) | Tick e espectado corretos, inclusive após reiniciar o CS2 | ✅ |
| 3. Overlay | `overlay.py`: janela transparente com os elementos da v1 (+ itens 7–10 da §3) | Avançar e voltar no replay: o gráfico acompanha com erro ≤ ~2 ticks | ✅ |
| 4. Controle | `cope.py`: janela de controle, verificação de `-insecure`, validação da demo, atalhos F8/F9, re-anexar | Fluxo da seção 6 funciona de ponta a ponta | ✅ |

## 10. Riscos e pontos a confirmar

- **Offsets mudam a cada patch do CS2.** Mitigação: `update_offsets.py` (baixa do cs2-dumper).
- ~~Tick e espectado na memória~~ — resolvido na fase 2: tick da demo = `serverTickCount` − offset por demo; espectado via controller local → `m_hPawn` → observer services → `m_hObserverTarget`.
- **Velocidades máximas:** AK-47, M4A4, M4A1-S, Galil, FAMAS e Deagle conferidas pelo platô de corrida na demo. **SG 553 e AUG não conferidas** (valores e nomes de exibição `SG 553`/`AUG`), nem o valor 150 com mira.
- ~~Props do `demoparser2`~~ — resolvido: botões `FORWARD/BACK/LEFT/RIGHT/DUCK/JUMP/FIRE/RIGHTCLICK`; Shift vem de `is_walking`; velocidade calculada pelo deslocamento X/Y entre ticks (Z ignorado).
- **Aberto:** alinhamento de 1 tick da velocidade (pos[t]−pos[t−1] atribuída a t) não conferido contra referência in-game.
- **Ao voltar no replay**, a leitura do tick pode ter um valor transitório por um frame; o overlay só exibe, sem efeito colateral.
