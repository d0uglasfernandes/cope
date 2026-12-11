"""Fase 2 — leitura SOMENTE-LEITURA da memória do cs2.exe: tick atual e jogador espectado.

Recusa anexar se o CS2 não foi aberto com -insecure (PRD §5).
Comandos (ex.: demo_gototick) vão por netcon (-netconport), nunca por escrita em memória.
Rodado direto, vira sonda: imprime tick da demo e espectado a cada 0,5 s.
    .venv/Scripts/python cs2mem.py [demo.dem]
"""
import json
import socket
import sys
import time
from pathlib import Path

import psutil
import pymem
import pymem.process

from i18n import t

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
OFFSETS = Path(__file__).with_name("offsets.json")
ENTITY_STRIDE = 0x70  # tamanho de CEntityIdentity no entity list (confirmado no build 14201)


class NotInsecure(RuntimeError):
    pass


class CS2:
    def __init__(self):
        proc = next((p for p in psutil.process_iter(["name", "cmdline"])
                     if (p.info["name"] or "").lower() == "cs2.exe"), None)
        if proc is None:
            raise RuntimeError(t("cs2_not_running"))
        args = [a.lower() for a in proc.info["cmdline"]]
        if "-insecure" not in args:
            raise NotInsecure(t("not_insecure"))
        # -netconport N: console TCP do CS2, usado só para ENVIAR comandos (ex.: demo_gototick). Opcional.
        i = args.index("-netconport") if "-netconport" in args else -1
        self.netcon_port = int(args[i + 1]) if 0 <= i < len(args) - 1 and args[i + 1].isdigit() else None

        # Handle só de leitura, sem SeDebugPrivilege (o padrão do pymem pede acesso total).
        self.pm = pymem.Pymem()
        self.pm.process_id = proc.pid
        self.pm.process_handle = pymem.process.open(
            proc.pid, debug=False, process_access=PROCESS_QUERY_INFORMATION | PROCESS_VM_READ)
        if not self.pm.process_handle:
            raise RuntimeError(t("cant_open", pid=proc.pid))

        o = json.loads(OFFSETS.read_text(encoding="utf-8"))
        self.build = o["info"]["build_number"]
        self.off = o["offsets"]
        self.cls = o["client_dll"]
        client = pymem.process.module_from_name(self.pm.process_handle, "client.dll")
        engine = pymem.process.module_from_name(self.pm.process_handle, "engine2.dll")
        if not client or not engine:
            raise RuntimeError(t("cs2_loading"))
        self.client, self.engine = client.lpBaseOfDll, engine.lpBaseOfDll

    def command(self, cmd):
        """Envia um comando ao console do CS2 via netcon (TCP local). Não toca na memória."""
        if self.netcon_port is None:
            raise RuntimeError(t("no_netcon"))
        with socket.create_connection(("127.0.0.1", self.netcon_port), timeout=0.5) as s:
            s.sendall(cmd.encode() + b"\n")

    # --- leitura ---
    def u64(self, a): return self.pm.read_ulonglong(a)
    def u32(self, a): return self.pm.read_uint(a)
    def i32(self, a): return self.pm.read_int(a)
    def field(self, cls, name): return self.cls[cls]["fields"][name]

    def game_build(self):
        return self.i32(self.engine + self.off["engine2.dll"]["dwBuildNumber"])

    def entity(self, index):
        elist = self.u64(self.client + self.off["client.dll"]["dwEntityList"])
        chunk = self.u64(elist + 0x10 + 8 * (index >> 9))
        return self.u64(chunk + ENTITY_STRIDE * (index & 0x1FF)) if chunk else 0

    def server_tick(self):
        """Tick do servidor no replay. Tick da demo = isto - parse_demo.server_tick_offset(dem)."""
        e = self.off["engine2.dll"]
        ngc = self.u64(self.engine + e["dwNetworkGameClient"])
        return self.i32(ngc + e["dwNetworkGameClient_serverTickCount"])

    def observer_services(self):
        """Observer services do pawn observador: controller local -> m_hPawn.
        (No replay, dwLocalPlayerPawn NÃO é o observador e tem observer services nulo.)"""
        ctrl = self.u64(self.client + self.off["client.dll"]["dwLocalPlayerController"])
        h = self.u32(ctrl + self.field("CBasePlayerController", "m_hPawn")) if ctrl else 0
        pawn = self.entity(h & 0x7FFF) if h else 0
        return self.u64(pawn + self.field("C_BasePlayerPawn", "m_pObserverServices")) if pawn else 0

    def alive(self):
        return psutil.pid_exists(self.pm.process_id)

    def player_steamids(self):
        """steamids (str) dos controllers de jogador carregados (índices 1..64; 0 = bot/GOTV, ignorado)."""
        ids = set()
        for i in range(1, 65):
            c = self.entity(i)
            sid = self.u64(c + self.field("CBasePlayerController", "m_steamID")) if c else 0
            if sid:
                ids.add(str(sid))
        return ids

    def spectated(self):
        """(nome, steamid, modo) do espectado, ou None."""
        obs = self.observer_services()
        if not obs:
            return None
        target = self.u32(obs + self.field("CPlayer_ObserverServices", "m_hObserverTarget"))
        mode = self.i32(obs + self.field("CPlayer_ObserverServices", "m_iObserverMode"))
        for i in range(1, 65):  # controllers dos jogadores ficam nos índices 1..64
            c = self.entity(i)
            if c and (self.u32(c + self.field("CCSPlayerController", "m_hPlayerPawn")) & 0x7FFF) == (target & 0x7FFF):
                name = self.pm.read_bytes(c + self.field("CBasePlayerController", "m_iszPlayerName"), 128)
                name = name.split(b"\0")[0].decode("utf-8", "replace")
                return name, self.u64(c + self.field("CBasePlayerController", "m_steamID")), mode
        return f"handle {target:#x} sem controller", None, mode


def probe(dem):
    from parse_demo import server_tick_offset
    sys.stdout.reconfigure(encoding="utf-8")
    cs = CS2()
    offset = server_tick_offset(dem)
    print(f"offsets build {cs.build} · jogo build {cs.game_build()} · {dem.name} offset {offset}")
    while True:
        try:
            print(f"tick demo {cs.server_tick() - offset} · espectado {cs.spectated()}", flush=True)
        except pymem.exception.MemoryReadError as e:
            print("erro de leitura:", e, flush=True)
        time.sleep(0.5)


if __name__ == "__main__":
    from parse_demo import REPLAYS
    probe(Path(sys.argv[1]) if len(sys.argv) > 1 else max(REPLAYS.glob("*.dem"), key=lambda p: p.stat().st_mtime))
