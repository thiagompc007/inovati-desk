#!/usr/bin/env python3
"""Aplica a marca e o servidor do Inovati Desk sobre o código do RustDesk.

Uso: python aplicar_marca.py PASTA_DO_RUSTDESK
Lê marca/config.json e marca/icones/icone.png. Cada troca confere quantas vezes
o trecho original aparece: se o RustDesk mudar numa versão nova, o script para
em vez de gerar um programa pela metade. Nada é gravado antes de tudo conferir.
"""
import argparse, base64, binascii, json, re, subprocess, sys
from pathlib import Path
from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent

def falha(msg):
    sys.exit(f"ERRO: {msg}")

def carregar(args):
    c = json.loads((RAIZ / "marca/config.json").read_text(encoding="utf-8"))
    for k in ("servidor", "chave_publica", "codigo_fonte"):
        if getattr(args, k):
            c[k] = getattr(args, k)
    c["site"] = c["site"] or c["codigo_fonte"]
    # O nome vira serviço do Windows, pasta e chave de registro.
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{1,30}", c["nome"]) or "rustdesk" in c["nome"].lower():
        falha("'nome' deve ter só letras, números e hífen, e não pode conter RustDesk")
    if not re.fullmatch(r"[^\"\\$\r\n]{1,60}", c["empresa"]):
        falha("'empresa' tem caracteres não aceitos")
    if not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?", c["servidor"]):
        falha("preencha 'servidor' em marca/config.json (domínio, sem http:// e sem porta)")
    try:
        ok = len(base64.b64decode(c["chave_publica"], validate=True)) == 32
    except binascii.Error:
        ok = False
    if not ok:
        falha("'chave_publica' deve ser o conteúdo de id_ed25519.pub do servidor")
    for k in ("site", "codigo_fonte"):
        if not re.fullmatch(r"https://[A-Za-z0-9./_~%#?=&-]+", c[k]):
            falha(f"'{k}' deve ser um endereço https://")
    return c

def trocas(c):
    n, emp, src = c["nome"], c["empresa"], c["codigo_fonte"]
    direitos = "Copyright © 2026 Purslane Tech Pte. Ltd. All rights reserved."
    novos_direitos = f"{direitos} Modificado por {emp} (AGPL-3.0)."
    vazio = "RwLock<HashMap<String, String>> = Default::default();"
    def mapa(*pares):
        itens = ", ".join(f'("{k}".to_owned(), "{v}".to_owned())' for k, v in pares)
        return f"RwLock<HashMap<String, String>> = RwLock::new(HashMap::from([{itens}]));"
    cfg = "libs/hbb_common/src/config.rs"
    about = "flutter/lib/desktop/pages/desktop_setting_page.dart"
    inst = "flutter/lib/desktop/pages/install_page.dart"
    # (arquivo, trecho original, trecho novo, quantidade esperada)
    return [
        (cfg, 'APP_NAME: RwLock<String> = RwLock::new("RustDesk".to_owned())',
              f'APP_NAME: RwLock<String> = RwLock::new("{n}".to_owned())', 1),
        (cfg, 'PROD_RENDEZVOUS_SERVER: RwLock<String> = RwLock::new("".to_owned())',
              f'PROD_RENDEZVOUS_SERVER: RwLock<String> = RwLock::new("{c["servidor"]}".to_owned())', 1),
        (cfg, 'RENDEZVOUS_SERVERS: &[&str] = &["rs-ny.rustdesk.com"]',
              f'RENDEZVOUS_SERVERS: &[&str] = &["{c["servidor"]}"]', 1),
        (cfg, 'RS_PUB_KEY: &str = "OeVuKk5nlHiXp+APNn0Y3pC1Iwpwn44JGqrQCsWqmBw="',
              f'RS_PUB_KEY: &str = "{c["chave_publica"]}"', 1),
        # Sem API do RustDesk Pro: não envia inventário e esconde login e agenda online.
        (cfg, f"BUILTIN_SETTINGS: {vazio}", f'BUILTIN_SETTINGS: {mapa(("register-device", "N"))}', 1),
        (cfg, f"HARD_SETTINGS: {vazio}",
              f'HARD_SETTINGS: {mapa(("disable-account", "Y"), ("disable-ab", "Y"))}', 1),

        ("Cargo.toml", direitos, novos_direitos, 1),
        ("Cargo.toml", 'ProductName = "RustDesk"', f'ProductName = "{n}"', 1),
        ("Cargo.toml", 'FileDescription = "RustDesk Remote Desktop"', f'FileDescription = "{n}"', 1),
        ("Cargo.toml", 'OriginalFilename = "rustdesk.exe"', f'OriginalFilename = "{n}.exe"', 1),
        ("libs/portable/Cargo.toml", direitos, novos_direitos, 1),
        ("libs/portable/Cargo.toml", 'ProductName = "RustDesk"', f'ProductName = "{n}"', 1),
        ("libs/portable/Cargo.toml", 'FileDescription = "RustDesk Remote Desktop"', f'FileDescription = "{n}"', 1),
        ("libs/portable/Cargo.toml", 'OriginalFilename = "rustdesk.exe"', f'OriginalFilename = "{n}.exe"', 1),

        ("flutter/windows/runner/Runner.rc", '"Purslane Tech Pte. Ltd." "\\0"', f'"{emp}" "\\0"', 1),
        ("flutter/windows/runner/Runner.rc", '"RustDesk Remote Desktop"', f'"{n}"', 1),
        ("flutter/windows/runner/Runner.rc", direitos, novos_direitos, 1),
        ("flutter/windows/runner/Runner.rc", '"rustdesk.exe"', f'"{n}.exe"', 1),
        ("flutter/windows/runner/Runner.rc", '"ProductName", "RustDesk"', f'"ProductName", "{n}"', 1),
        ("flutter/windows/runner/main.cpp", 'app_name = L"RustDesk"', f'app_name = L"{n}"', 1),

        # Links da interface. O crédito "Desenvolvido por RustDesk" continua visível.
        (about, "launchUrlString('https://rustdesk.com/privacy.html')", f"launchUrlString('{c['site']}')", 1),
        (about, "launchUrlString('https://rustdesk.com')", f"launchUrlString('{c['site']}')", 1),
        (about, "Purslane Tech Pte. Ltd.\\n$license",
                f"Purslane Tech Pte. Ltd.\\n{n}: RustDesk modificado por {emp}, sob a licença AGPL-3.0.\\n"
                f"Código-fonte: {src}\\n$license", 1),
        (inst, "https://rustdesk.com/privacy.html", src, 2),
    ]

def gravar_icones(alvo):
    origem = RAIZ / "marca/icones/icone.png"
    img = Image.open(origem).convert("RGBA")
    if img.width != img.height or img.width < 256:
        falha("marca/icones/icone.png deve ser quadrado, com 256 px ou mais")
    tam = [(t, t) for t in (16, 20, 24, 32, 40, 48, 64, 128, 256)]
    for f in ("res/icon.ico", "res/tray-icon.ico", "flutter/windows/runner/resources/app_icon.ico",
              "flutter/assets/icon.ico"):
        img.save(alvo / f, sizes=tam)
    for f, t in (("res/icon.png", 512), ("flutter/assets/icon.png", 256), ("res/32x32.png", 32),
                 ("res/64x64.png", 64), ("res/128x128.png", 128), ("res/128x128@2x.png", 256)):
        img.resize((t, t), Image.LANCZOS).save(alvo / f)
    logo = RAIZ / "marca/icones/logo.png"  # opcional: aparece no topo da tela inicial
    if logo.exists():
        Image.open(logo).save(alvo / "flutter/assets/logo.png")

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--servidor"); ap.add_argument("--chave-publica"); ap.add_argument("--codigo-fonte")
    args = ap.parse_args()
    c, alvo = carregar(args), args.pasta

    commit = subprocess.run(["git", "-C", str(alvo), "rev-parse", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    if commit != c["rustdesk_commit"]:
        falha(f"esperava o RustDesk {c['rustdesk_versao']} ({c['rustdesk_commit'][:10]}), achei {commit[:10] or 'nada'}")

    textos, erros = {}, []
    for arq, velho, novo, qtd in trocas(c):
        if arq not in textos:
            textos[arq] = (alvo / arq).read_bytes().decode("utf-8")
        achou = textos[arq].count(velho)
        if achou != qtd:
            erros.append(f"{arq}: esperava {qtd}x, achei {achou}x: {velho[:70]}")
        textos[arq] = textos[arq].replace(velho, novo)
    if erros:
        falha("nada foi alterado.\n  " + "\n  ".join(erros))
    for arq, t in textos.items():
        (alvo / arq).write_bytes(t.encode("utf-8"))
    gravar_icones(alvo)
    print(f"Marca {c['nome']} aplicada: servidor {c['servidor']}, {len(textos)} arquivos e os ícones.")

if __name__ == "__main__":
    main()
