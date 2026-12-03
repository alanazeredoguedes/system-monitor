"""Lista de processos do Windows com uma única chamada de sistema (NtQuerySystemInformation).

O psutil gasta ~5 ms por processo para ler tempo de CPU e memória no Windows (centenas de
processos = segundos). Aqui, uma chamada devolve nome, tempo de CPU e memória de todos de uma vez
(poucos milissegundos).
"""

import ctypes
from ctypes import wintypes

SystemProcessInformation = 5
STATUS_INFO_LENGTH_MISMATCH = 0xC0000004


class _UnicodeString(ctypes.Structure):
    _fields_ = [("Length", ctypes.c_ushort), ("MaximumLength", ctypes.c_ushort),
                ("Buffer", ctypes.c_void_p)]


class _SystemProcessInformation(ctypes.Structure):
    """Começo de SYSTEM_PROCESS_INFORMATION (o ctypes cuida do alinhamento em 32 e 64 bits)."""
    _fields_ = [
        ("NextEntryOffset", ctypes.c_ulong),
        ("NumberOfThreads", ctypes.c_ulong),
        ("WorkingSetPrivateSize", ctypes.c_longlong),
        ("HardFaultCount", ctypes.c_ulong),
        ("NumberOfThreadsHighWatermark", ctypes.c_ulong),
        ("CycleTime", ctypes.c_ulonglong),
        ("CreateTime", ctypes.c_longlong),
        ("UserTime", ctypes.c_longlong),
        ("KernelTime", ctypes.c_longlong),
        ("ImageName", _UnicodeString),
        ("BasePriority", ctypes.c_long),
        ("UniqueProcessId", ctypes.c_void_p),
        ("InheritedFromUniqueProcessId", ctypes.c_void_p),
        ("HandleCount", ctypes.c_ulong),
        ("SessionId", ctypes.c_ulong),
        ("UniqueProcessKey", ctypes.c_void_p),
        ("PeakVirtualSize", ctypes.c_size_t),
        ("VirtualSize", ctypes.c_size_t),
        ("PageFaultCount", ctypes.c_ulong),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
    ]


class WinProcs:
    """`read()` -> {pid: (nome, tempo_de_cpu_em_segundos, rss_em_bytes)}. Levanta OSError se falhar."""

    def __init__(self):
        self._nt = ctypes.WinDLL("ntdll")
        self._nt.NtQuerySystemInformation.argtypes = [
            ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
        self._nt.NtQuerySystemInformation.restype = wintypes.LONG
        self._buf = ctypes.create_string_buffer(1 << 20)

    def read(self):
        needed = ctypes.c_ulong(0)
        for _ in range(8):  # a lista pode crescer entre duas chamadas
            status = self._nt.NtQuerySystemInformation(
                SystemProcessInformation, self._buf, len(self._buf), ctypes.byref(needed))
            if status & 0xFFFFFFFF == STATUS_INFO_LENGTH_MISMATCH:
                self._buf = ctypes.create_string_buffer(needed.value + (256 << 10))
                continue
            break
        if status != 0:
            raise OSError(f"NtQuerySystemInformation falhou: 0x{status & 0xFFFFFFFF:08X}")

        base = ctypes.addressof(self._buf)
        out, off = {}, 0
        while True:
            info = _SystemProcessInformation.from_address(base + off)
            pid = info.UniqueProcessId or 0
            if pid:  # 0 = "System Idle Process"
                n, buf = info.ImageName.Length // 2, info.ImageName.Buffer
                name = ctypes.wstring_at(buf, n) if (n and buf) else "System"
                out[pid] = (name, (info.UserTime + info.KernelTime) / 1e7, info.WorkingSetSize)
            if not info.NextEntryOffset:
                break
            off += info.NextEntryOffset
        return out
