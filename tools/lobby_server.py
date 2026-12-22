#!/usr/bin/env python3
"""Clean-room UDP Lobby Directory, LAN Discovery & NAT-Friendly Relay Server for OpenTerasKasi.

Runs on a single UDP port (default 7847) with zero third-party dependencies and handles:
  1. Lobby Directory ("PXLB" packets):
     - ANNOUNCE  (type 1): host registers/refreshes an open lobby room (code, direct port,
       relay flag, input delay, player count, game serial, build identity, room name).
     - LIST      (type 2): client requests active rooms -> server responds with
       ROOM_LIST (type 3) listing open rooms and their public host IP/port or relay code.
     - REMOVE    (type 4): host removes room immediately on cancel or exit.
  2. NAT-Friendly UDP Relay ("PXRL" / "PXNP" packets):
     - PXRL (12 bytes): registers host (role=0) or guest (role=1) UDP endpoint for room_code.
     - PXNP (any size): forwarded verbatim between the paired host and guest endpoints so
       neither player needs router port forwarding.
  3. LAN Broadcast Discovery helper (UDP port 7846):
     - Lets local-network players see open Direct P2P / LAN hosts automatically in the GUI.

Usage:
    python3 -B tools/lobby_server.py --bind 0.0.0.0 --port 7847

SPDX-License-Identifier: Apache-2.0 (with the project's AI Attribution Addendum)
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import select
import socket
import struct
import threading
import time

PXLB_MAGIC = b"PXLB"
PXRL_MAGIC = b"PXRL"
PXNP_MAGIC = b"PXNP"

PXLB_ANNOUNCE = 1
PXLB_LIST = 2
PXLB_ROOM_LIST = 3
PXLB_REMOVE = 4

DEFAULT_PORT = 7847
LAN_DISCOVERY_PORT = 7846
DEFAULT_GAME_ID = "SLUS-00562"

ROOM_TTL_SEC = 18.0
RELAY_TTL_SEC = 45.0

# ANNOUNCE payload after 8-byte header ("PXLB", type=1, ver=1, reserved=0):
#   room_code(u32), direct_port(u16), relay_mode(u8), delay(u8), players(u8), pad(3B),
#   identity(u64), game_id(16s), room_name(28s)  => 64 bytes (+8 = 72 bytes total)
ANNOUNCE_FMT = "<IHBBB3xQ16s28s"
ANNOUNCE_SIZE = struct.calcsize(ANNOUNCE_FMT)

# ROOM_LIST entry (80 bytes each):
#   room_code(u32), direct_port(u16), relay_mode(u8), delay(u8), players(u8), pad(3B),
#   identity(u64), host_ip(16s), game_id(16s), room_name(28s)
ENTRY_FMT = "<IHBBB3xQ16s16s28s"
ENTRY_SIZE = struct.calcsize(ENTRY_FMT)


@dataclass
class LobbyRoom:
    room_code: int
    room_name: str
    host_ip: str
    direct_port: int
    relay_mode: int
    delay: int
    players: int
    identity: int
    game_id: str
    owner: tuple[str, int]
    updated_at: float


@dataclass
class RelaySlot:
    host: tuple[str, int] | None = None
    guest: tuple[str, int] | None = None
    updated_at: float = 0.0


def parse_host_port(spec: str, default_port: int = DEFAULT_PORT) -> tuple[str, int]:
    spec = spec.strip()
    if ":" in spec:
        host, port_s = spec.rsplit(":", 1)
        return host.strip() or "127.0.0.1", int(port_s)
    return spec or "127.0.0.1", default_port


def pack_announce(
    room_code: int,
    room_name: str,
    direct_port: int,
    relay_mode: int,
    delay: int,
    players: int = 1,
    identity: int = 0,
    game_id: str = DEFAULT_GAME_ID,
) -> bytes:
    gid = game_id.encode("ascii", "ignore")[:15].ljust(16, b"\x00")
    name_b = room_name.encode("ascii", "ignore")[:27].ljust(28, b"\x00")
    head = struct.pack("<4sBBH", PXLB_MAGIC, PXLB_ANNOUNCE, 1, 0)
    body = struct.pack(
        ANNOUNCE_FMT,
        room_code & 0xFFFFFFFF,
        direct_port & 0xFFFF,
        relay_mode & 0xFF,
        max(1, min(30, delay)),
        max(1, min(2, players)),
        identity & 0xFFFFFFFFFFFFFFFF,
        gid,
        name_b,
    )
    return head + body


def pack_list_request(game_id: str = "") -> bytes:
    gid = game_id.encode("ascii", "ignore")[:15].ljust(16, b"\x00")
    return struct.pack("<4sBBH16s", PXLB_MAGIC, PXLB_LIST, 1, 0, gid)


def pack_remove(room_code: int) -> bytes:
    return struct.pack("<4sBBHI", PXLB_MAGIC, PXLB_REMOVE, 1, 0, room_code & 0xFFFFFFFF)


def unpack_room_list(data: bytes) -> list[dict]:
    if len(data) < 8 or data[:4] != PXLB_MAGIC or data[4] != PXLB_ROOM_LIST:
        return []
    count = data[5]
    rooms: list[dict] = []
    off = 8
    for _ in range(count):
        if off + ENTRY_SIZE > len(data):
            break
        code, dport, rmode, delay, players, ident, ip_b, gid_b, name_b = struct.unpack_from(
            ENTRY_FMT, data, off
        )
        off += ENTRY_SIZE
        rooms.append(
            {
                "room_code": code,
                "direct_port": dport,
                "relay_mode": bool(rmode),
                "delay": delay,
                "players": players,
                "identity": ident,
                "host_ip": ip_b.split(b"\x00", 1)[0].decode("ascii", "replace"),
                "game_id": gid_b.split(b"\x00", 1)[0].decode("ascii", "replace"),
                "room_name": name_b.split(b"\x00", 1)[0].decode("ascii", "replace"),
            }
        )
    return rooms


class LobbyRelayServer:
    def __init__(self, bind_addr: str = "0.0.0.0", port: int = DEFAULT_PORT) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((bind_addr, port))
        self.sock.setblocking(False)
        self.port = self.sock.getsockname()[1]
        self.rooms: dict[int, LobbyRoom] = {}
        self.relays: dict[int, RelaySlot] = {}
        self.endpoint_to_room: dict[tuple[str, int], tuple[int, int]] = {}
        self.relayed_packets = 0

    def close(self) -> None:
        self.sock.close()

    def prune(self, now: float) -> None:
        stale_rooms = [k for k, r in self.rooms.items() if now - r.updated_at > ROOM_TTL_SEC]
        for k in stale_rooms:
            del self.rooms[k]
        stale_relays = [k for k, s in self.relays.items() if now - s.updated_at > RELAY_TTL_SEC]
        for k in stale_relays:
            slot = self.relays.pop(k)
            if slot.host:
                self.endpoint_to_room.pop(slot.host, None)
            if slot.guest:
                self.endpoint_to_room.pop(slot.guest, None)

    def _encode_room_list(self, now: float, game_filter: str = "") -> bytes:
        self.prune(now)
        active = [
            r for r in self.rooms.values()
            if not game_filter or not r.game_id or r.game_id == game_filter
        ]
        active.sort(key=lambda r: r.updated_at, reverse=True)
        active = active[:16]
        out = bytearray(struct.pack("<4sBBH", PXLB_MAGIC, PXLB_ROOM_LIST, len(active), 0))
        for r in active:
            ip_b = r.host_ip.encode("ascii", "ignore")[:15].ljust(16, b"\x00")
            gid_b = r.game_id.encode("ascii", "ignore")[:15].ljust(16, b"\x00")
            name_b = r.room_name.encode("ascii", "ignore")[:27].ljust(28, b"\x00")
            out.extend(
                struct.pack(
                    ENTRY_FMT,
                    r.room_code & 0xFFFFFFFF,
                    r.direct_port & 0xFFFF,
                    r.relay_mode & 0xFF,
                    r.delay & 0xFF,
                    r.players & 0xFF,
                    r.identity & 0xFFFFFFFFFFFFFFFF,
                    ip_b,
                    gid_b,
                    name_b,
                )
            )
        return bytes(out)

    def handle_packet(self, data: bytes, addr: tuple[str, int], now: float | None = None) -> None:
        if now is None:
            now = time.monotonic()
        if len(data) < 4:
            return
        magic = data[:4]
        if magic == PXLB_MAGIC and len(data) >= 8:
            ptype = data[4]
            if ptype == PXLB_ANNOUNCE and len(data) >= 8 + ANNOUNCE_SIZE:
                code, dport, rmode, delay, players, ident, gid_b, name_b = struct.unpack_from(
                    ANNOUNCE_FMT, data, 8
                )
                gid = gid_b.split(b"\x00", 1)[0].decode("ascii", "replace").strip()
                name = name_b.split(b"\x00", 1)[0].decode("ascii", "replace").strip() or f"ROOM {code}"
                self.rooms[code] = LobbyRoom(
                    room_code=code,
                    room_name=name,
                    host_ip=addr[0],
                    direct_port=dport,
                    relay_mode=rmode,
                    delay=max(1, min(30, delay)),
                    players=max(1, min(2, players)),
                    identity=ident,
                    game_id=gid,
                    owner=addr,
                    updated_at=now,
                )
            elif ptype == PXLB_LIST:
                game_filter = ""
                if len(data) >= 24:
                    game_filter = data[8:24].split(b"\x00", 1)[0].decode("ascii", "replace").strip()
                self.sock.sendto(self._encode_room_list(now, game_filter), addr)
            elif ptype == PXLB_REMOVE and len(data) >= 12:
                (code,) = struct.unpack_from("<I", data, 8)
                room = self.rooms.get(code)
                if room and room.owner == addr:
                    del self.rooms[code]
        elif magic == PXRL_MAGIC and len(data) >= 12:
            room_code, role = struct.unpack_from("<IB", data, 4)
            slot = self.relays.setdefault(room_code, RelaySlot())
            slot.updated_at = now
            if role == 0:
                if slot.host and slot.host != addr:
                    self.endpoint_to_room.pop(slot.host, None)
                slot.host = addr
                self.endpoint_to_room[addr] = (room_code, 0)
            else:
                if slot.guest and slot.guest != addr:
                    self.endpoint_to_room.pop(slot.guest, None)
                slot.guest = addr
                self.endpoint_to_room[addr] = (room_code, 1)
                if room_code in self.rooms:
                    self.rooms[room_code].players = 2
                    self.rooms[room_code].updated_at = now
        elif magic == PXNP_MAGIC:
            mapping = self.endpoint_to_room.get(addr)
            if not mapping:
                return
            room_code, role = mapping
            slot = self.relays.get(room_code)
            if not slot:
                return
            slot.updated_at = now
            peer = slot.guest if role == 0 else slot.host
            if peer:
                self.sock.sendto(data, peer)
                self.relayed_packets += 1

    def poll_once(self, timeout: float = 0.05) -> int:
        r, _, _ = select.select([self.sock], [], [], timeout)
        count = 0
        now = time.monotonic()
        if r:
            while True:
                try:
                    data, addr = self.sock.recvfrom(2048)
                    self.handle_packet(data, addr, now)
                except OSError:
                    # Nothing left to read, a previous UDP destination that disappeared (WinError 10054 on
                    # recvfrom), a datagram over 2048 bytes on Windows, or a sender we cannot answer, such as
                    # source port 0. None may stop the server for the other players.
                    break
                count += 1
        self.prune(now)
        return count

    def serve_forever(self) -> None:
        print(f"OpenTerasKasi Lobby & Relay Server listening on UDP port {self.port}", flush=True)
        try:
            while True:
                self.poll_once(0.1)
        except KeyboardInterrupt:
            pass
        finally:
            self.close()


def query_lobby_server(server_spec: str, game_id: str = DEFAULT_GAME_ID, timeout: float = 0.6) -> list[dict]:
    """Query a Lobby & Relay server for open rooms matching `game_id`."""
    host, port = parse_host_port(server_spec, DEFAULT_PORT)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(timeout)
    try:
        sock.sendto(pack_list_request(game_id), (host, port))
        data, _ = sock.recvfrom(4096)
        rooms = unpack_room_list(data)
        for r in rooms:
            r["source"] = "lobby"
            r["server"] = f"{host}:{port}"
        return rooms
    except OSError:
        return []
    finally:
        sock.close()


def discover_lan_rooms(game_id: str = DEFAULT_GAME_ID, timeout: float = 0.45) -> list[dict]:
    """Broadcast a PXLB_LIST probe on LAN UDP 7846 and collect responses from local hosts."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(0.12)
    found: dict[tuple[str, int, int], dict] = {}
    try:
        sock.sendto(pack_list_request(game_id), ("255.255.255.255", LAN_DISCOVERY_PORT))
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                data, addr = sock.recvfrom(4096)
            except socket.timeout:
                continue
            for r in unpack_room_list(data):
                if game_id and r.get("game_id") and r["game_id"] != game_id:
                    continue
                if not r.get("host_ip") or r["host_ip"] == "0.0.0.0":
                    r["host_ip"] = addr[0]
                r["source"] = "lan"
                key = (r["host_ip"], r["direct_port"], r["room_code"])
                found[key] = r
    except OSError:
        pass
    finally:
        sock.close()
    return list(found.values())


class RoomAnnouncer:
    """Background announcer while hosting: refreshes the Lobby Server and answers LAN probes."""

    def __init__(
        self,
        room_code: int,
        room_name: str,
        direct_port: int,
        relay_mode: bool,
        delay: int,
        lobby_server: str = "",
        game_id: str = DEFAULT_GAME_ID,
    ) -> None:
        self.room_code = room_code
        self.room_name = room_name
        self.direct_port = direct_port
        self.relay_mode = relay_mode
        self.delay = delay
        self.lobby_server = lobby_server.strip()
        self.game_id = game_id
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=1.5)

    def _run(self) -> None:
        lobby_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        lan_sock: socket.socket | None = None
        try:
            lan_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            lan_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            lan_sock.bind(("", LAN_DISCOVERY_PORT))
            lan_sock.setblocking(False)
        except OSError:
            if lan_sock:
                lan_sock.close()
            lan_sock = None

        target = parse_host_port(self.lobby_server, DEFAULT_PORT) if self.lobby_server else None
        announce_pkt = pack_announce(
            self.room_code, self.room_name, self.direct_port, int(self.relay_mode),
            self.delay, players=1, identity=0, game_id=self.game_id,
        )
        # Single-room ROOM_LIST reply for LAN discovery probes
        lan_reply = bytearray(struct.pack("<4sBBH", PXLB_MAGIC, PXLB_ROOM_LIST, 1, 0))
        lan_reply.extend(
            struct.pack(
                ENTRY_FMT,
                self.room_code & 0xFFFFFFFF,
                self.direct_port & 0xFFFF,
                int(self.relay_mode),
                max(1, min(30, self.delay)),
                1,
                0,
                b"0.0.0.0".ljust(16, b"\x00"),
                self.game_id.encode("ascii", "ignore")[:15].ljust(16, b"\x00"),
                self.room_name.encode("ascii", "ignore")[:27].ljust(28, b"\x00"),
            )
        )
        last_sent = 0.0
        try:
            while not self._stop.is_set():
                now = time.monotonic()
                if target and now - last_sent >= 4.0:
                    try:
                        lobby_sock.sendto(announce_pkt, target)
                    except OSError:
                        pass
                    last_sent = now
                if lan_sock is not None:
                    r, _, _ = select.select([lan_sock], [], [], 0.2)
                    if r:
                        try:
                            data, addr = lan_sock.recvfrom(512)
                            if len(data) >= 8 and data[:4] == PXLB_MAGIC and data[4] == PXLB_LIST:
                                lan_sock.sendto(bytes(lan_reply), addr)
                        except OSError:
                            pass
                else:
                    self._stop.wait(0.2)
        finally:
            if target:
                try:
                    lobby_sock.sendto(pack_remove(self.room_code), target)
                except OSError:
                    pass
            lobby_sock.close()
            if lan_sock:
                lan_sock.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bind", default="0.0.0.0", help="bind IPv4 address (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"UDP port (default: {DEFAULT_PORT})")
    args = parser.parse_args(argv)
    LobbyRelayServer(args.bind, args.port).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
