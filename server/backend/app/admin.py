from __future__ import annotations

import argparse
import sys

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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Administracao do Medidor de Nivel")
    subparsers = parser.add_subparsers(dest="command", required=True)

    sensor_add = subparsers.add_parser("sensor-add", help="Cadastra um sensor e imprime o token do dispositivo")
    sensor_add.add_argument("sensor_id", help="Identificador do sensor, ex.: cisterna-1")
    sensor_add.add_argument("height_cm", type=float, help="Altura do sensor acima do fundo, em cm")
    sensor_add.set_defaults(func=_sensor_add)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
