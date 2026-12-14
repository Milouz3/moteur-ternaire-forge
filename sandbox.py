import ctypes
import mmap
import sys


class Sandbox:
    """Exécute un bytecode x86_64 avec RAX = A et RDX = B sur Windows, Linux et macOS."""

    @staticmethod
    def _preambule_abi() -> str:
        if sys.platform.startswith("win"):
            # Windows x64 : arg1 = RCX, arg2 = RDX -> RAX = A, RDX = B
            return "4889c8"
        # System V AMD64 (Linux/macOS) : arg1 = RDI, arg2 = RSI -> RAX = A, RDX = B
        return "4889f84889f2"

    @staticmethod
    def executer(hex_opcodes: str, val_a: int, val_b: int) -> tuple[bool, int | None]:
        try:
            flux = Sandbox._preambule_abi() + hex_opcodes.strip()
            buffer_bytes = bytes.fromhex(flux)
            taille = len(buffer_bytes)
            if taille == 0:
                return False, None

            alloc_size = max(taille, 4096)

            if sys.platform.startswith("win"):
                kernel32 = ctypes.windll.kernel32
                kernel32.VirtualAlloc.restype = ctypes.c_void_p
                kernel32.VirtualAlloc.argtypes = [
                    ctypes.c_void_p,
                    ctypes.c_size_t,
                    ctypes.c_ulong,
                    ctypes.c_ulong,
                ]
                kernel32.VirtualFree.restype = ctypes.c_bool
                kernel32.VirtualFree.argtypes = [
                    ctypes.c_void_p,
                    ctypes.c_size_t,
                    ctypes.c_ulong,
                ]

                adresse = kernel32.VirtualAlloc(
                    None, ctypes.c_size_t(alloc_size), 0x1000 | 0x2000, 0x40
                )
                if not adresse:
                    return False, None

                try:
                    ctypes.memmove(adresse, buffer_bytes, taille)
                    fn_type = ctypes.CFUNCTYPE(
                        ctypes.c_int64, ctypes.c_int64, ctypes.c_int64
                    )
                    fn = fn_type(adresse)
                    res = fn(ctypes.c_int64(val_a), ctypes.c_int64(val_b))
                    return True, int(res)
                finally:
                    kernel32.VirtualFree(adresse, 0, 0x8000)

            mem = mmap.mmap(
                -1,
                alloc_size,
                prot=mmap.PROT_READ | mmap.PROT_WRITE | mmap.PROT_EXEC,
            )
            try:
                mem.write(buffer_bytes)
                buf_type = ctypes.c_char * alloc_size
                adresse = ctypes.addressof(buf_type.from_buffer(mem))
                fn_type = ctypes.CFUNCTYPE(
                    ctypes.c_int64, ctypes.c_int64, ctypes.c_int64
                )
                fn = fn_type(adresse)
                res = fn(ctypes.c_int64(val_a), ctypes.c_int64(val_b))
                return True, int(res)
            finally:
                mem.close()
        except Exception:
            return False, None