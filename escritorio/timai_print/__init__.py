"""Timai Desktop: asistente para la PC y la impresora 3D (app de escritorio)."""

VERSION = "0.9.78"

import socket as _socket

_direcciones = _socket.getaddrinfo


def _primero_la_que_anda(*a, **k):
    """IPv4 primero y la otra de respaldo. En muchas casas la IPv6 figura pero no llega, y Python la esperaba hasta el final: 15 segundos parado por cada página."""
    return sorted(_direcciones(*a, **k), key=lambda x: x[0] != _socket.AF_INET)


_socket.getaddrinfo = _primero_la_que_anda
