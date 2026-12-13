"""Leitura sem o cache do Windows (FILE_FLAG_NO_BUFFERING): o que está de fato gravado no disco."""
import ctypes as C
import ctypes.wintypes as W
import hashlib

K = C.WinDLL('kernel32', use_last_error=True)
K.CreateFileW.restype = W.HANDLE
K.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p, W.DWORD, W.DWORD, W.HANDLE]
K.ReadFile.argtypes = [W.HANDLE, C.c_void_p, W.DWORD, C.POINTER(W.DWORD), C.c_void_p]
K.SetFilePointerEx.argtypes = [W.HANDLE, C.c_longlong, C.POINTER(C.c_longlong), W.DWORD]
K.VirtualAlloc.restype = C.c_void_p
K.VirtualAlloc.argtypes = [C.c_void_p, C.c_size_t, W.DWORD, W.DWORD]
K.VirtualFree.argtypes = [C.c_void_p, C.c_size_t, W.DWORD]
K.CloseHandle.argtypes = [W.HANDLE]
GENERIC_READ, SHARE_READ, OPEN_EXISTING = 0x80000000, 1, 3
NO_BUFFERING, SEQUENTIAL = 0x20000000, 0x08000000
BLOCK = 8 * 2**20


class Direto:
    """Arquivo aberto sem cache; lê blocos alinhados e devolve bytes."""

    def __init__(self, path):
        self.h = K.CreateFileW(path, GENERIC_READ, SHARE_READ, None, OPEN_EXISTING, NO_BUFFERING | SEQUENTIAL, None)
        if self.h in (None, W.HANDLE(-1).value):
            raise OSError(C.get_last_error(), f'CreateFileW sem cache falhou: {path}')
        self.buf = K.VirtualAlloc(None, BLOCK, 0x3000, 0x04)

    def read_at(self, offset, size):
        """Lê [offset, offset+size) do disco (alinha internamente a 4096)."""
        start = offset - offset % 4096
        out = bytearray()
        pos = start
        K.SetFilePointerEx(self.h, pos, None, 0)
        need = offset + size
        while pos < need:
            got = W.DWORD()
            want = min(BLOCK, ((need - pos + 4095) // 4096) * 4096)
            if not K.ReadFile(self.h, self.buf, want, C.byref(got), None):
                raise OSError(C.get_last_error(), 'ReadFile sem cache falhou')
            if got.value == 0:
                break
            out += C.string_at(self.buf, got.value)
            pos += got.value
            if got.value < want:
                break
        return bytes(out[offset - start: offset - start + size])

    def sha256(self):
        h = hashlib.sha256()
        K.SetFilePointerEx(self.h, 0, None, 0)
        total = 0
        while True:
            got = W.DWORD()
            if not K.ReadFile(self.h, self.buf, BLOCK, C.byref(got), None):
                raise OSError(C.get_last_error(), 'ReadFile sem cache falhou')
            if got.value == 0:
                return h.hexdigest(), total
            h.update(C.string_at(self.buf, got.value))
            total += got.value

    def close(self):
        K.VirtualFree(self.buf, 0, 0x8000)
        K.CloseHandle(self.h)


def sha256_direto(path, size=None):
    d = Direto(path)
    try:
        h, n = d.sha256()
    finally:
        d.close()
    if size is not None and n < size:
        raise OSError(f'leitura curta: {n} de {size}')
    return h
