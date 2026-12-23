#!/usr/bin/env python3
"""Testa um servidor do Inovati Desk falando o protocolo real do RustDesk.

Uso: python testar_servidor.py ENDERECO CHAVE_PUBLICA [--relay-anunciado HOST:PORTA]
Só usa a biblioteca padrão. Registra um computador fictício com ID aleatório.
"""
import argparse, hashlib, os, random, socket, sys, threading, uuid

# --- protobuf mínimo -------------------------------------------------------
def varint(n):
    out = bytearray()
    while True:
        b, n = n & 0x7F, n >> 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)

def campo(num, valor):
    if isinstance(valor, int):
        return varint(num << 3) + varint(valor)
    if isinstance(valor, str):
        valor = valor.encode()
    return varint(num << 3 | 2) + varint(len(valor)) + valor

def ler(dados):
    pos, campos = 0, {}
    def v():
        nonlocal pos
        r = s = 0
        while True:
            b = dados[pos]; pos += 1
            r |= (b & 0x7F) << s; s += 7
            if not b & 0x80:
                return r
    while pos < len(dados):
        tag = v()
        if tag & 7 == 0:
            campos[tag >> 3] = v()
        elif tag & 7 == 2:
            n = v(); campos[tag >> 3] = dados[pos:pos + n]; pos += n
        else:
            raise ValueError("tipo protobuf inesperado")
    return campos

# --- enquadramento TCP -----------------------------------------------------
def quadro(d):
    n = len(d)
    if n <= 0x3F: return bytes([n << 2]) + d
    if n <= 0x3FFF: return (n << 2 | 1).to_bytes(2, "little") + d
    raise ValueError("mensagem grande demais para o teste")

def exato(s, n):
    buf = bytearray()
    while len(buf) < n:
        p = s.recv(min(65536, n - len(buf)))
        if not p:
            raise ConnectionError("conexão fechada pelo servidor")
        buf += p
    return bytes(buf)

def receber(s):
    b0 = exato(s, 1); extra = b0[0] & 3
    n = int.from_bytes(b0 + (exato(s, extra) if extra else b""), "little") >> 2
    return ler(exato(s, n))

def tcp(host, porta):
    return socket.create_connection((host, porta), timeout=8)

# --- testes ----------------------------------------------------------------
falhas = 0
def confere(nome, ok, detalhe=""):
    global falhas
    falhas += not ok
    print(f"[{'OK' if ok else 'FALHOU'}] {nome}" + (f" ({detalhe})" if detalhe else ""))

def teste(nome, fn):
    try:
        confere(nome, *fn())
    except Exception as e:
        confere(nome, False, f"{type(e).__name__}: {e}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("host"); ap.add_argument("chave")
    ap.add_argument("--relay-anunciado")
    a = ap.parse_args()
    meu_id = str(random.randint(100_000_000, 999_999_999))
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); udp.settimeout(8)
    destino = (socket.gethostbyname(a.host), 21116)
    if destino[0].startswith("127."):
        sys.exit("Use o IP de rede ou o domínio: vindo de 127.0.0.1 o servidor abre o console de administração.")

    def pergunta_udp(num, corpo, resposta):
        udp.sendto(campo(num, corpo), destino)
        r = ler(udp.recv(4096))
        if resposta not in r:
            raise ValueError(f"resposta inesperada: campos {list(r)}")
        return ler(r[resposta])

    def registro():
        r = pergunta_udp(6, campo(1, meu_id), 7)
        if r.get(2) != 1: return False, "servidor não pediu a chave do computador"
        corpo = campo(1, meu_id) + campo(2, uuid.uuid4().bytes) + campo(3, os.urandom(32))
        r = pergunta_udp(15, corpo, 16)
        if r.get(1, 0) != 0: return False, f"resultado {r.get(1)}"
        r = pergunta_udp(6, campo(1, meu_id), 7)
        return r.get(2, 0) == 0, f"ID {meu_id}"

    def nat():
        with tcp(a.host, 21115) as s:
            s.sendall(quadro(campo(20, b"")))
            porta = ler(receber(s)[21]).get(1)
            return bool(porta), f"porta vista: {porta}"

    def conexao(id_alvo, chave):
        s = tcp(a.host, 21116)
        s.sendall(quadro(campo(8, campo(1, id_alvo) + campo(3, chave) + campo(6, "1.5.5"))))
        return s

    def chave_errada():
        with conexao(meu_id, "chave-errada") as s:
            return ler(receber(s)[11]).get(3) == 3, "recusado"

    def id_inexistente():
        with conexao("1", a.chave) as s:
            return ler(receber(s)[11]).get(3, 0) == 0, "ID não existe"

    def apresentacao():
        with conexao(meu_id, a.chave):
            r = ler(udp.recv(4096))
            if 9 in r: relay = ler(r[9]).get(2, b"")
            elif 12 in r: relay = ler(r[12]).get(2, b"")
            else: return False, f"campos {list(r)}"
            relay = relay.decode()
            certo = a.relay_anunciado is None or relay == a.relay_anunciado
            return bool(relay) and certo, f"relay anunciado: {relay}"

    def pede_relay(sala, chave):
        s = tcp(a.host, 21117)
        s.sendall(quadro(campo(18, campo(1, meu_id) + campo(2, sala) + campo(6, chave))))
        return s

    def relay_errado():
        with pede_relay(str(uuid.uuid4()), "") as s:
            s.settimeout(4)
            try: fechado = s.recv(1) == b""
            except socket.timeout: return False, "aceitou sem chave: relay aberto"
            except ConnectionError: fechado = True
            return fechado, "recusado"

    def relay_dados():
        import time
        sala, carga = str(uuid.uuid4()), os.urandom(16 * 1024 * 1024)
        with pede_relay(sala, a.chave) as x:
            time.sleep(0.5)
            with pede_relay(sala, a.chave) as y:
                time.sleep(0.5)
                x.settimeout(40); y.settimeout(40)
                def envia():
                    try: x.sendall(carga)
                    except OSError: pass  # a falha aparece no lado que recebe
                t = threading.Thread(target=envia, daemon=True)
                ini = time.time(); t.start()
                rec = exato(y, len(carga)); seg = time.time() - ini
                igual = hashlib.sha256(rec).digest() == hashlib.sha256(carga).digest()
                y.sendall(b"volta")
                return igual and exato(x, 5) == b"volta", f"16 MB íntegros, {16/seg:.0f} MB/s, ida e volta"

    teste("UDP 21116: registra um computador", registro)
    teste("TCP 21115: teste de NAT", nat)
    teste("TCP 21116: chave errada é recusada", chave_errada)
    teste("TCP 21116: ID desconhecido", id_inexistente)
    teste("TCP 21116: apresenta o técnico ao cliente", apresentacao)
    teste("TCP 21117: relay sem chave é recusado", relay_errado)
    teste("TCP 21117: relay transfere dados", relay_dados)
    print(f"\n{'TUDO CERTO' if not falhas else f'{falhas} teste(s) falharam'}")
    sys.exit(bool(falhas))

if __name__ == "__main__":
    main()
