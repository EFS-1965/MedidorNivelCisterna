from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

from . import store


def _sensor_add(args: argparse.Namespace) -> int:
    store.initialize_database()
    try:
        token = store.create_sensor(args.sensor_id, args.height_cm)
    except store.InvalidSensorError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    print(f"Sensor '{args.sensor_id}' cadastrado (altura {args.height_cm} cm).")
    print(f"Token do dispositivo (guarde-o, nao sera exibido de novo):\n{token}")
    print("Configure DEVICE_TOKEN em firmware/MedidorNivelCisterna/secrets.h")
    return 0


def _ask_password() -> str | None:
    password = getpass.getpass("Senha (8 a 128 caracteres): ")
    if password != getpass.getpass("Repita a senha: "):
        print("Erro: as senhas nao conferem.", file=sys.stderr)
        return None
    return password


def _user_add(args: argparse.Namespace) -> int:
    store.initialize_database()
    password = _ask_password()
    if password is None:
        return 1
    try:
        store.create_user(args.username, password)
    except ValueError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    print(f"Usuario '{args.username.strip().lower()}' criado.")
    return 0


def _user_password(args: argparse.Namespace) -> int:
    store.initialize_database()
    password = _ask_password()
    if password is None:
        return 1
    try:
        found = store.set_password(args.username, password)
    except ValueError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    if not found:
        print("Erro: usuario nao encontrado.", file=sys.stderr)
        return 1
    print("Senha alterada; sessoes abertas encerradas.")
    return 0


def _firmware_publish(args: argparse.Namespace) -> int:
    store.initialize_database()
    try:
        image = sys.stdin.buffer.read() if args.file == "-" else Path(args.file).read_bytes()
        version = store.publish_firmware(image)
    except (OSError, store.InvalidFirmwareError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    print(f"Firmware versao {version} publicado; a placa o instala no proximo envio.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Administracao do Medidor de Nivel")
    subparsers = parser.add_subparsers(dest="command", required=True)

    sensor_add = subparsers.add_parser("sensor-add", help="Cadastra um sensor e imprime o token do dispositivo")
    sensor_add.add_argument("sensor_id", help="Identificador do sensor, ex.: cisterna-1")
    sensor_add.add_argument("height_cm", type=float, help="Altura do sensor acima do fundo, em cm")
    sensor_add.set_defaults(func=_sensor_add)

    user_add = subparsers.add_parser("user-add", help="Cria um usuario do painel (pede a senha)")
    user_add.add_argument("username")
    user_add.set_defaults(func=_user_add)

    user_password = subparsers.add_parser("user-password", help="Troca a senha de um usuario")
    user_password.add_argument("username")
    user_password.set_defaults(func=_user_password)

    firmware = subparsers.add_parser("firmware-publish", help="Publica um firmware para atualizacao pelo WiFi")
    firmware.add_argument("file", help="Arquivo .bin, ou - para ler da entrada padrao")
    firmware.set_defaults(func=_firmware_publish)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
