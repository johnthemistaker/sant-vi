"""Conta endpoints WASAPI de saída ativos na sessão do launcher."""
import ctypes as C
from uuid import UUID

POINTER = C.c_void_p
GUID = C.c_byte * 16
CLSID = GUID.from_buffer_copy(UUID("bcde0395-e52f-467c-8e3d-c4579291692e").bytes_le)
IID = GUID.from_buffer_copy(UUID("a95664d2-9614-4f35-a746-de8db63617e6").bytes_le)


def check(hr):
    if hr < 0:
        raise OSError(f"MMDevice HRESULT 0x{hr & 0xffffffff:08x}")


def method(obj, slot, restype, *params):
    vtable = C.cast(obj, C.POINTER(C.POINTER(POINTER))).contents
    return C.WINFUNCTYPE(restype, POINTER, *params)(vtable[slot])


def count_active():
    ole = C.WinDLL("ole32.dll")
    ole.CoInitializeEx.argtypes = (POINTER, C.c_ulong)
    ole.CoInitializeEx.restype = C.c_long
    ole.CoUninitialize.argtypes = ()
    ole.CoUninitialize.restype = None
    ole.CoCreateInstance.argtypes = (
        C.POINTER(GUID), POINTER, C.c_ulong, C.POINTER(GUID), C.POINTER(POINTER),
    )
    ole.CoCreateInstance.restype = C.c_long
    check(ole.CoInitializeEx(None, 0))
    enumerator, collection = POINTER(), POINTER()
    try:
        check(ole.CoCreateInstance(C.byref(CLSID), None, 1, C.byref(IID), C.byref(enumerator)))
        enum_audio = method(enumerator, 3, C.c_long, C.c_int, C.c_ulong, C.POINTER(POINTER))
        check(enum_audio(enumerator, 0, 1, C.byref(collection)))  # eRender, DEVICE_STATE_ACTIVE
        count = C.c_uint()
        check(method(collection, 3, C.c_long, C.POINTER(C.c_uint))(collection, C.byref(count)))
        return count.value
    finally:
        for obj in (collection, enumerator):
            if obj:
                method(obj, 2, C.c_ulong)(obj)
        ole.CoUninitialize()


if __name__ == "__main__":
    print(count_active())
