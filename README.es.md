# Cope

[English](README.md) · [Português (BR)](README.pt-BR.md) · **Español**

Overlay de velocidad y counter-strafe sobre el **replay de una demo** de CS2.
Muestra un gráfico de velocidad (±2 s) con la línea del 34% del arma, las teclas WASD/Shift/Ctrl/Space y el mouse, y marca cada disparo (preciso o impreciso) y cada acierto.

Solo Windows. Uso personal/offline.

## Requisitos

- Windows 10/11
- Python **3.11** ([python.org](https://www.python.org/downloads/)). Durante la instalación, marca "Add python.exe to PATH".
- CS2 instalado

## Instalación (una vez)

En `cmd.exe`, dentro de la carpeta del proyecto:

```
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Configurar CS2

En Steam: CS2 → Propiedades → Opciones de lanzamiento:

```
-insecure -netconport 2121
```

- `-insecure` es **obligatorio**. La herramienta lee la memoria del juego y se niega a funcionar sin esta opción.
  **Con `-insecure` no puedes entrar a servidores con VAC.** Quita la opción antes de jugar online.
- `-netconport 2121` es opcional. Con él, hacer clic en el gráfico lleva la demo a ese tick. Sin él, todo lo demás funciona.
- Modo de pantalla: **pantalla completa en ventana** o ventana. En pantalla completa exclusiva el overlay no aparece.

## Uso

1. Abre CS2 y reproduce la demo (`playdemo replays/NOMBRE`).
2. En `cmd.exe`, en la carpeta del proyecto:
   ```
   .venv\Scripts\python cope.py
   ```
3. En la ventana de control, haz clic en **Carpeta…** y elige la carpeta de replays de CS2. Se guarda en `cope_config.json`, así que solo hace falta la primera vez.
   La ruta por defecto de Steam es `C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo\replays`.
4. Elige la misma demo y haz clic en **Cargar**. La primera vez que se abre cada demo tarda (parse); después queda en caché en un `.cope.parquet` junto al `.dem`.

Atajos:

| Tecla | Acción |
|---|---|
| F8 | muestra/oculta el overlay |
| F9 | alterna entre seguir al jugador espectado y un jugador fijo |
| Alt + rueda del mouse (sobre el overlay) | agranda/achica el overlay |
| Arrastrar | mueve el overlay |

Para salir, cierra la ventana de control o presiona Ctrl+C en la consola.

Solo demos de Premier. Armas: rifles y Deagle.

## Idioma

Inglés por defecto; también portugués (BR) y español. Cámbialo en el campo **Idioma** de la ventana de control —
se aplica al instante (ventana y overlay) y se guarda en `cope_config.json`.

## Después de un parche de CS2

Si la herramienta deja de leer datos (valores en cero o errores), cambiaron los offsets de memoria. Actualízalos con:

```
.venv\Scripts\python update_offsets.py
```

Descarga los offsets del proyecto público [cs2-dumper](https://github.com/a2x/cs2-dumper) a `offsets.json`.

## Otros scripts

Sin el argumento `demo.dem`, los scripts de abajo buscan la carpeta fija `REPLAYS` definida en `parse_demo.py`.

- `parse_demo.py [demo.dem] [--player NOMBRE] [--round N] [--csv salida.csv]`: análisis de la demo en la consola, sin el juego.
- Pruebas: `.venv\Scripts\python -m unittest`
