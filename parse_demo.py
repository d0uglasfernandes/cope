"""Fase 1 — parse de demo CS2: lista cada tiro com velocidade, limite e se foi preciso.

Uso:
    .venv/Scripts/python parse_demo.py [demo.dem] [--player NOME] [--round N] [--csv saida.csv]

Sem demo: usa a mais recente da pasta replays do CS2.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from demoparser2 import DemoParser

REPLAYS = Path(r"D:\SteamLibrary\steamapps\common\Counter-Strike Global Offensive\game\csgo\replays")
TICKRATE = 64
ACCURACY_FRACTION = 0.34  # tiro preciso se velocidade horizontal < 34% da velocidade máxima da arma

# nome no evento weapon_fire -> (velocidade máxima, velocidade máxima com mira; None = sem mira)
# AK/M4s/Galil/FAMAS/Deagle conferidos pelo platô de corrida na demo; AUG/SG 553 ainda não conferidos.
MAX_SPEED = {
    "weapon_ak47": (215, None),
    "weapon_m4a1": (225, None),            # M4A4
    "weapon_m4a1_silencer": (225, None),   # M4A1-S
    "weapon_galilar": (215, None),
    "weapon_famas": (220, None),
    "weapon_sg556": (210, 150),
    "weapon_aug": (220, 150),
    "weapon_deagle": (230, None),
}

# active_weapon_name (por tick) -> chave de MAX_SPEED. "SG 553"/"AUG" não apareceram em demo ainda: nomes não conferidos.
WEAPON_BY_DISPLAY = {
    "AK-47": "weapon_ak47", "M4A4": "weapon_m4a1", "M4A1-S": "weapon_m4a1_silencer",
    "Galil AR": "weapon_galilar", "FAMAS": "weapon_famas", "SG 553": "weapon_sg556",
    "AUG": "weapon_aug", "Desert Eagle": "weapon_deagle",
}

# Props por tick guardadas no cache (também servem ao overlay da fase 3).
# Não existe prop de botão Walk: Shift vem de is_walking (estado do pawn).
TICK_PROPS = ["X", "Y", "Z", "active_weapon_name", "is_scoped", "is_walking",
              "FORWARD", "BACK", "LEFT", "RIGHT", "DUCK", "JUMP", "FIRE", "RIGHTCLICK", "total_rounds_played"]


def load_ticks(dem: Path) -> pd.DataFrame:
    """Dados por tick de todos os jogadores, com velocidade horizontal. Cache .parquet ao lado do .dem."""
    cache = dem.with_name(dem.name + ".cope.parquet")
    if cache.exists() and cache.stat().st_mtime >= dem.stat().st_mtime:
        df = pd.read_parquet(cache)
        if set(TICK_PROPS) <= set(df.columns):  # cache de versão antiga sem alguma prop -> refaz
            return df

    df = DemoParser(str(dem)).parse_ticks(TICK_PROPS)
    df["steamid"] = df["steamid"].astype(str)
    df = df.sort_values(["steamid", "tick"], ignore_index=True)

    # demoparser2 não expõe velocidade networked; a prop "velocity" dele vem atrasada 1 tick.
    # Velocidade no tick t = deslocamento horizontal de t-1 para t. Lacunas de tick e teleportes (spawn) -> NaN.
    g = df.groupby("steamid")
    dt = g["tick"].diff()
    speed = np.hypot(g["X"].diff(), g["Y"].diff()) / dt * TICKRATE
    df["speed"] = speed.where((dt == 1) & (speed < 1000))

    df.to_parquet(cache)
    return df


def server_tick_offset(dem: Path) -> int:
    """Tick do servidor (o que o CS2 expõe em memória no replay) menos o tick da demo. Constante por demo."""
    d = DemoParser(str(dem)).parse_ticks(["CCSPlayerController.m_nTickBase"])
    return int((d["CCSPlayerController.m_nTickBase"] - d["tick"]).mode()[0])


def shots(dem: Path, ticks: pd.DataFrame) -> pd.DataFrame:
    ev = DemoParser(str(dem)).parse_event("weapon_fire")
    ev = ev[ev["weapon"].isin(MAX_SPEED)].rename(columns={"user_steamid": "steamid", "user_name": "player"})
    ev["steamid"] = ev["steamid"].astype(str)
    df = ev.merge(ticks[["tick", "steamid", "speed", "is_scoped", "total_rounds_played"]],
                  on=["tick", "steamid"], how="left")

    def max_speed(r):
        normal, scoped = MAX_SPEED[r["weapon"]]
        return scoped if scoped and r["is_scoped"] else normal

    df["limit"] = df.apply(max_speed, axis=1) * ACCURACY_FRACTION
    df["status"] = np.where(df["speed"].isna(), "?",
                            np.where(df["speed"] < df["limit"], "preciso", "impreciso"))
    df["round"] = df["total_rounds_played"].astype("Int64") + 1
    df["weapon"] = df["weapon"].str.removeprefix("weapon_")
    return df[["round", "tick", "steamid", "player", "weapon", "is_scoped", "speed", "limit", "status"]].round(1)


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # nomes de jogador com unicode (ex.: ƃn0p) quebram cp1252 ao redirecionar
    ap =argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("demo", nargs="?", type=Path)
    ap.add_argument("--player", help="filtra por parte do nome")
    ap.add_argument("--round", type=int)
    ap.add_argument("--csv", type=Path)
    a = ap.parse_args()

    dem = a.demo or max(REPLAYS.glob("*.dem"), key=lambda p: p.stat().st_mtime)
    df = shots(dem, load_ticks(dem))
    if a.player:
        df = df[df["player"].str.contains(a.player, case=False, regex=False)]
    if a.round:
        df = df[df["round"] == a.round]

    df = df.drop(columns="steamid")
    if a.csv:
        df.to_csv(a.csv, index=False)
    print(df.to_string(index=False))
    print(f"\n{len(df)} tiros · {(df['status'] == 'impreciso').sum()} imprecisos · {(df['status'] == '?').sum()} sem velocidade")


if __name__ == "__main__":
    main()
