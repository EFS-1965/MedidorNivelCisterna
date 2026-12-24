#!/usr/bin/env bash
# Compila o firmware e o publica no servidor; a placa o instala pelo WiFi no
# envio seguinte. Antes, aumente FIRMWARE_VERSION no .ino.
set -euo pipefail
cd "$(dirname "$0")"

DOMINIO="${MEDIDOR_DOMINIO:-bombaweb.armazemdedados.net.br}"
CHAVE="${MEDIDOR_SSH_KEY:-$HOME/.ssh/bombaweb_deploy_ed25519}"
# O servidor e identificado no known_hosts pelo IP.
SERVIDOR="${MEDIDOR_SSH:-root@$(getent ahostsv4 "$DOMINIO" | awk 'NR==1 {print $1}')}"

SAIDA="$(mktemp -d)"
trap 'rm -rf "$SAIDA"' EXIT

arduino-cli compile --fqbn esp32:esp32:nologo_esp32c3_super_mini \
  --build-property "compiler.cpp.extra_flags=-DUSE_HTTPS" \
  --build-path "$SAIDA" MedidorNivelCisterna

# O binario contem a senha do WiFi e o token: so trafega por SSH e HTTPS.
ssh -o BatchMode=yes -i "$CHAVE" "$SERVIDOR" \
  'docker exec -i medidor-nivel python -m backend.app.admin firmware-publish -' \
  < "$SAIDA/MedidorNivelCisterna.ino.bin"
