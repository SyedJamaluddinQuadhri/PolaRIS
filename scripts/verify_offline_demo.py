"""Launch the Linux demo with outbound sockets blocked, for local verification."""

import ctypes as c
import errno
import os
import socket
from pathlib import Path

SCMP_ACT_ALLOW = 0x7FFF0000
SCMP_ACT_ERRNO = 0x00050000
SCMP_CMP_NE = 1


class ArgumentComparison(c.Structure):
    _fields_ = [("index", c.c_uint), ("op", c.c_int), ("value", c.c_uint64), ("mask", c.c_uint64)]


def block_outbound() -> None:
    seccomp = c.CDLL("libseccomp.so.2")
    seccomp.seccomp_init.argtypes = [c.c_uint32]
    seccomp.seccomp_init.restype = c.c_void_p
    seccomp.seccomp_syscall_resolve_name.argtypes = [c.c_char_p]
    seccomp.seccomp_rule_add_array.argtypes = [
        c.c_void_p, c.c_uint32, c.c_int, c.c_uint, c.POINTER(ArgumentComparison),
    ]
    seccomp.seccomp_load.argtypes = [c.c_void_p]
    seccomp.seccomp_release.argtypes = [c.c_void_p]

    context = seccomp.seccomp_init(SCMP_ACT_ALLOW)
    if not context:
        raise RuntimeError("Could not initialize the outbound network filter.")

    def deny(name: bytes, argument: ArgumentComparison | None = None) -> None:
        number = seccomp.seccomp_syscall_resolve_name(name)
        comparison = c.pointer(argument) if argument is not None else None
        if number < 0 or seccomp.seccomp_rule_add_array(
            context, SCMP_ACT_ERRNO | errno.ENETUNREACH, number, int(argument is not None), comparison,
        ) != 0:
            raise RuntimeError(f"Could not block {name.decode()} for the demo.")

    try:
        for name in (b"connect", b"sendmsg", b"sendmmsg", b"io_uring_setup"):
            deny(name)
        # Accepted HTTP sockets can reply with a null destination in sendto().
        deny(b"sendto", ArgumentComparison(4, SCMP_CMP_NE, 0, 0))
        if seccomp.seccomp_load(context) != 0:
            raise RuntimeError("Could not install the outbound network filter.")
    finally:
        seccomp.seccomp_release(context)


if __name__ == "__main__":
    block_outbound()
    with socket.socket() as probe:
        if probe.connect_ex(("192.0.2.1", 443)) != errno.ENETUNREACH:
            raise RuntimeError("The TCP egress probe was not blocked.")
    with socket.socket(type=socket.SOCK_DGRAM) as probe:
        try:
            probe.sendto(b"offline-demo-probe", ("192.0.2.1", 53))
        except OSError as error:
            if error.errno != errno.ENETUNREACH:
                raise
        else:
            raise RuntimeError("The UDP egress probe was not blocked.")
    print("Outbound TCP and UDP probes blocked. Starting PolaRIS.", flush=True)
    launcher = str(Path(__file__).resolve().with_name("demo.sh"))
    os.execv(launcher, [launcher])
