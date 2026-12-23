#!/usr/bin/env bash
# Instala ou atualiza o servidor do Inovati Desk em uma VPS Linux.
# Uso: sudo ./instalar.sh remoto.suaempresa.com.br
set -euo pipefail
cd "$(dirname "$0")"

erro() { echo "ERRO: $*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || erro "rode com sudo."

ENDERECO="${1:-}"
if [ -z "$ENDERECO" ] && [ -f .env ]; then ENDERECO="$(sed -n 's/^SERVIDOR=//p' .env)"; fi
[ -n "$ENDERECO" ] || erro "informe o endereço. Ex.: sudo ./instalar.sh remoto.suaempresa.com.br"
[[ "$ENDERECO" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ ]] \
  || erro "use só o domínio ou IP, sem http:// e sem porta."

docker compose version >/dev/null 2>&1 \
  || erro "Docker com o plugin compose não encontrado. Instale: https://docs.docker.com/engine/install/"

IP_DNS="$(getent ahostsv4 "$ENDERECO" | awk 'NR==1{print $1}' || true)"
# Sem DNS, o hbbs descarta o endereço do relay na partida e só o relê ao reiniciar.
[ -n "$IP_DNS" ] || erro "$ENDERECO ainda não resolve no DNS. Crie o registro A apontando para esta VPS, espere propagar e rode de novo."
echo "Endereço $ENDERECO aponta para $IP_DNS"

# Porta ocupada por outro programa faria o servidor falhar sem explicação clara.
if [ -z "$(docker ps -q -f name='^inovatidesk-hbb')" ] \
   && ss -Hltun 2>/dev/null | grep -qE ':2111[5-9]([^0-9]|$)'; then
  erro "alguma porta entre 21115 e 21119 já está em uso. Confira com: ss -ltunp | grep 2111"
fi

echo "SERVIDOR=$ENDERECO" > .env
install -d -m 700 dados

# O hbbs sobe primeiro e cria o par de chaves; o hbbr reaproveita o mesmo par.
docker compose up -d hbbs
for _ in $(seq 1 30); do [ -s dados/id_ed25519.pub ] && [ -s dados/id_ed25519 ] && break; sleep 1; done
[ -s dados/id_ed25519 ] || { docker compose logs --tail 30 hbbs; erro "o servidor não gerou a chave."; }
chmod 600 dados/id_ed25519
docker compose up -d
sleep 3
# Em uma reinstalação o contêiner já existia: reinicia para reler o DNS.
docker compose restart hbbs >/dev/null 2>&1
sleep 2
docker compose logs --since 15s hbbs 2>&1 | grep -q 'relay-servers=\["' \
  || { docker compose logs --tail 30 hbbs; erro "o servidor não aceitou o endereço do relay."; }

for s in hbbs hbbr; do
  [ "$(docker inspect -f '{{.State.Running}} {{.RestartCount}}' "inovatidesk-$s")" = "true 0" ] \
    || { docker compose logs --tail 30 "$s"; erro "$s não ficou no ar."; }
done

# Só mexe no firewall se ele já estiver ativo; ligar o ufw aqui poderia derrubar seu SSH.
if command -v ufw >/dev/null && ufw status | grep -q '^Status: active'; then
  ufw allow 21115:21117/tcp comment 'Inovati Desk' >/dev/null
  ufw allow 21116/udp comment 'Inovati Desk' >/dev/null
  echo "Firewall ufw: portas liberadas."
else
  echo "ufw inativo: nada alterado no firewall desta máquina."
fi

cat <<FIM

Servidor no ar.
  Endereço:      $ENDERECO
  Chave pública: $(cat dados/id_ed25519.pub)

No painel do provedor da VPS, libere: TCP 21115, 21116, 21117 e UDP 21116.
Faça backup de $(pwd)/dados e guarde em local seguro. O arquivo id_ed25519 é a
chave PRIVADA: não envie a ninguém. Se ela se perder, todos os clientes
precisarão de um programa novo.
FIM
