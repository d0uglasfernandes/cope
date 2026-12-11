"""Interface texts in en/pt/es. Language saved in cope_config.json (default: English)."""
import json
import string
from pathlib import Path

CONFIG = Path(__file__).with_name("cope_config.json")  # replays folder + language chosen by the user
LANGS = {"en": "English", "pt": "Português (BR)", "es": "Español"}
_COL = {code: i for i, code in enumerate(LANGS)}

# key: (en, pt, es)
TEXTS = {
    # control window (cope.py)
    "row_replays": ("Replays", "Replays", "Replays"),
    "row_demo": ("Demo", "Demo", "Demo"),
    "row_player": ("Player (F9)", "Jogador (F9)", "Jugador (F9)"),
    "row_language": ("Language", "Idioma", "Idioma"),
    "btn_folder": ("Folder…", "Pasta…", "Carpeta…"),
    "btn_browse": ("Browse…", "Outro…", "Otro…"),
    "btn_load": ("Load", "Carregar", "Cargar"),
    "show_overlay": ("Show overlay (F8)", "Mostrar overlay (F8)", "Mostrar overlay (F8)"),
    "follow_spectated": ("Follow spectated", "Seguir espectado", "Seguir al espectado"),
    "dlg_replays": ("CS2 replays folder", "Pasta de replays do CS2", "Carpeta de replays de CS2"),
    "dlg_demo": ("CS2 demo", "Demo do CS2", "Demo de CS2"),
    "pick_demo": ("pick a demo and click Load", "escolha a demo e clique em Carregar",
                  "elige la demo y haz clic en Cargar"),
    "no_demos": ("no demos in {path} — click Folder…", "nenhuma demo em {path} — clique em Pasta…",
                 "no hay demos en {path} — haz clic en Carpeta…"),
    "loading": ("loading {name}… (first time is slow: parse + cache)",
                "carregando {name}… (primeira vez demora: parse + cache)",
                "cargando {name}… (la primera vez tarda: parse + caché)"),
    "load_error": ("error reading {name}: {err}", "erro ao ler {name}: {err}", "error al leer {name}: {err}"),
    "ready_cmd": ("ready — run in the CS2 console:", "pronto — rode no console do CS2:",
                  "listo — ejecuta en la consola de CS2:"),
    "ready_outside": ("ready — demo is outside the CS2 folder; copy it to replays to open it with playdemo",
                      "pronto — demo fora da pasta do CS2; copie-a para replays para abrir com playdemo",
                      "listo — la demo está fuera de la carpeta de CS2; cópiala a replays para abrirla con playdemo"),
    "attached_load": ("attached · load the demo", "anexado · carregue a demo", "conectado · carga la demo"),
    "attached_reading": ("attached · reading memory…", "anexado · lendo memória…", "conectado · leyendo memoria…"),
    "attached_no_demo": ("attached · no demo playing in CS2", "anexado · nenhuma demo rodando no CS2",
                         "conectado · ninguna demo reproduciéndose en CS2"),
    "wrong_demo": ("WRONG DEMO — CS2 is playing another match", "DEMO ERRADA — o CS2 está rodando outra partida",
                   "DEMO EQUIVOCADA — CS2 está reproduciendo otra partida"),
    "synced_no_netcon": ("synced · no -netconport (clicking the graph won't seek)",
                         "sincronizado · sem -netconport (clique no gráfico não navega)",
                         "sincronizado · sin -netconport (clic en el gráfico no navega)"),
    "synced": ("synced", "sincronizado", "sincronizado"),
    # cs2mem.py
    "cs2_not_running": ("cs2.exe is not running", "cs2.exe não está rodando", "cs2.exe no se está ejecutando"),
    "not_insecure": ("CS2 open WITHOUT -insecure — refusing to attach (VAC risk). "
                     "Close CS2 and launch it with the -insecure launch option.",
                     "CS2 aberto SEM -insecure — recusando anexar (risco de VAC). "
                     "Feche o CS2 e abra com a launch option -insecure.",
                     "CS2 abierto SIN -insecure — se rechaza la conexión (riesgo de VAC). "
                     "Cierra CS2 y ábrelo con la opción de lanzamiento -insecure."),
    "cant_open": ("could not open cs2.exe (pid {pid}) for reading", "não consegui abrir cs2.exe (pid {pid}) para leitura",
                  "no se pudo abrir cs2.exe (pid {pid}) para lectura"),
    "cs2_loading": ("CS2 still loading (client.dll/engine2.dll missing)",
                    "CS2 ainda carregando (client.dll/engine2.dll ausentes)",
                    "CS2 todavía cargando (faltan client.dll/engine2.dll)"),
    "no_netcon": ("CS2 without -netconport — add '-netconport 2121' to the launch options",
                  "CS2 sem -netconport — adicione '-netconport 2121' às launch options",
                  "CS2 sin -netconport — agrega '-netconport 2121' a las opciones de lanzamiento"),
    # overlay.py
    "seek_failed": ("seek failed: {err}", "seek falhou: {err}", "seek falló: {err}"),
    "no_spectated": ("no spectated player", "sem espectado", "sin espectado"),
    "not_in_demo": ("{name} (not in demo)", "{name} (fora da demo)", "{name} (fuera de la demo)"),
    "fixed": ("{name} (fixed)", "{name} (fixo)", "{name} (fijo)"),
    "read_error": ("read error", "erro de leitura", "error de lectura"),
    "no_speed": ("no speed", "sem velocidade", "sin velocidad"),
    "speed_limit": ("{speed} u/s · limit {limit}", "{speed} u/s · limite {limit}", "{speed} u/s · límite {limit}"),
    "shot": ("SHOT {status}", "TIRO {status}", "DISPARO {status}"),
    "shot_accurate": ("ACCURATE", "PRECISO", "PRECISO"),
    "shot_inaccurate": ("INACCURATE", "IMPRECISO", "IMPRECISO"),
    "weapon_limit": ("{weapon} · limit {limit}", "{weapon} · limite {limit}", "{weapon} · límite {limit}"),
    "moving": ("✕ MOVING", "✕ ANDANDO", "✕ MOVIÉNDOSE"),
    "over_limit": ("{n} over limit", "{n} acima do limite", "{n} sobre el límite"),
    "console_loading": ("loading {name}…", "carregando {name}…", "cargando {name}…"),
    "console_ready": ("ready · {n} players · offset {offset} · run playdemo in CS2",
                      "pronto · {n} jogadores · offset {offset} · rode playdemo no CS2",
                      "listo · {n} jugadores · offset {offset} · ejecuta playdemo en CS2"),
}


def load_config():
    return json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}


def save_config(**changes):
    """Merges changes into cope_config.json (keeps the other keys)."""
    CONFIG.write_text(json.dumps({**load_config(), **changes}), encoding="utf-8")


lang = "en"


def set_lang(code):
    global lang
    lang = code if code in LANGS else "en"


def t(key, **kw):
    return TEXTS[key][_COL[lang]].format(**kw)


def placeholders(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


set_lang(load_config().get("lang", "en"))
