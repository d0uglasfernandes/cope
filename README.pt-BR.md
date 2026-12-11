# Cope

[English](README.md) · **Português (BR)** · [Español](README.es.md)

Overlay de velocidade e counter-strafe por cima do **replay de demo** do CS2.
Mostra um gráfico de velocidade (±2 s) com a linha de 34% da arma, as teclas WASD/Shift/Ctrl/Space e o mouse, e marca cada tiro (preciso ou impreciso) e cada acerto.

Só Windows. Uso pessoal/offline.

## Requisitos

- Windows 10/11
- Python **3.11** ([python.org](https://www.python.org/downloads/)). Na instalação, marque "Add python.exe to PATH".
- CS2 instalado

## Instalação (uma vez)

No `cmd.exe`, dentro da pasta do projeto:

```
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Configurar o CS2

Na Steam: CS2 → Propriedades → Opções de inicialização:

```
-insecure -netconport 2121
```

- `-insecure` é **obrigatório**. A ferramenta lê a memória do jogo e se recusa a rodar sem essa opção.
  **Com `-insecure` você não entra em servidores com VAC.** Tire a opção antes de jogar online.
- `-netconport 2121` é opcional. Com ele, clicar no gráfico pula a demo para aquele tick. Sem ele, todo o resto funciona.
- Modo de vídeo: **"Tela cheia em janela"** ou janela. Em tela cheia exclusiva o overlay não aparece.

## Uso

1. Abra o CS2 e rode a demo (`playdemo replays/NOME`).
2. No `cmd.exe`, na pasta do projeto:
   ```
   .venv\Scripts\python cope.py
   ```
3. Na janela de controle, clique em **Pasta…** e escolha a pasta de replays do CS2. Fica salvo em `cope_config.json`, então é só na primeira vez.
   O padrão da Steam é `C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo\replays`.
4. Escolha a mesma demo e clique em Carregar. A primeira abertura de cada demo demora (parse); depois fica em cache num `.cope.parquet` ao lado do `.dem`.

Atalhos:

| Tecla | Ação |
|---|---|
| F8 | mostra/esconde o overlay |
| F9 | alterna entre seguir o jogador espectado e um jogador fixo |
| Alt + roda do mouse (sobre o overlay) | aumenta/diminui o overlay |
| Arrastar | move o overlay |

Para sair, feche a janela de controle ou aperte Ctrl+C no console.

Só demos de Premier. Armas: rifles e Deagle.

## Idioma

Inglês por padrão; também português (BR) e espanhol. Troque no campo **Idioma** da janela de controle —
vale na hora (janela e overlay) e fica salvo em `cope_config.json`.

## Depois de um patch do CS2

Se a ferramenta parar de ler dados (valores zerados ou erros), os offsets de memória mudaram. Atualize com:

```
.venv\Scripts\python update_offsets.py
```

Ele baixa os offsets do projeto público [cs2-dumper](https://github.com/a2x/cs2-dumper) para `offsets.json`.

## Outros scripts

Sem o argumento `demo.dem`, os scripts abaixo procuram a pasta fixa `REPLAYS` em `parse_demo.py`.

- `parse_demo.py [demo.dem] [--player NOME] [--round N] [--csv saida.csv]`: análise da demo no console, sem o jogo.
- Testes: `.venv\Scripts\python -m unittest`
