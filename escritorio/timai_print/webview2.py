"""WebView2 desde Python puro (ctypes, solo x64). Sin paquetes.
Números = posición en la tabla de funciones COM (0-2 son de IUnknown)."""
import ctypes, traceback, uuid
from ctypes import POINTER, WINFUNCTYPE, byref, c_int, c_int64, c_long, c_ulong, c_void_p, c_wchar_p
from ctypes import wintypes as w

HR = ctypes.HRESULT                      # si la llamada falla, Python lanza OSError
ole32 = ctypes.OleDLL("ole32")
ole32.CoTaskMemFree.argtypes = [c_void_p]
ole32.CoTaskMemFree.restype = None


class GUID(ctypes.Structure):
    _fields_ = [("d", ctypes.c_ubyte * 16)]

    def __init__(self, texto=None):
        super().__init__()
        if texto:
            self.d[:] = uuid.UUID(texto).bytes_le

    def __str__(self):
        return str(uuid.UUID(bytes_le=bytes(self.d)))


IUNKNOWN = "00000000-0000-0000-c000-000000000046"
IID = {
    "Environment10": "ee0eb9df-6f12-46ce-b53f-3f47b9c928e0",
    "Controller2": "c979903e-d4ca-4228-92eb-47ee3fa96eab",
    "Settings4": "cb56846c-4168-4d53-b04f-03b6d6796ff2",
    "WebView2_4": "20d02d59-6df2-42dc-bd06-f98a694b1302",
    "WebView2_13": "f75f09a8-667e-4983-88d6-c8773f315e84",
    "WebView2_18": "7a626017-28be-49b2-b865-3ba2b3522d90",
    "WebView2_22": "db75dfc7-a857-4632-a398-6969dde26c0a",
    "Profile2": "fa740d4b-5eae-4344-a8ad-74be31925397",
}


def met(p, n, *tipos):
    """Función n de la interfaz p, lista para llamar."""
    tabla = ctypes.cast(p, POINTER(POINTER(c_void_p)))[0]
    f = WINFUNCTYPE(HR, c_void_p, *tipos)(tabla[n])
    return lambda *a: f(p, *a)


def leer(p, n, tipo=c_void_p):
    """get_X(tipo* valor)."""
    v = tipo()
    met(p, n, POINTER(tipo))(byref(v))
    return v if tipo is c_void_p else v.value


def texto(p, n):
    """get_X(LPWSTR* valor): la memoria la libera quien llama."""
    v = c_void_p()
    met(p, n, POINTER(c_void_p))(byref(v))
    try:
        return ctypes.wstring_at(v) if v else ""
    finally:
        ole32.CoTaskMemFree(v)


def pedir(p, iid):
    """QueryInterface."""
    v = c_void_p()
    met(p, 0, POINTER(GUID), POINTER(c_void_p))(GUID(IID.get(iid, iid)), byref(v))
    return v


def guardar(p):
    """AddRef: lo que llega a un manejador se pierde si no se guarda."""
    met(p, 1)()
    return c_void_p(p if isinstance(p, int) else p.value)


def soltar(p):
    met(p, 2)()


# ---- manejadores: objetos COM hechos a mano. Una sola tabla sirve para todos,
# porque en x64 todos los Invoke reciben (this, a, b) en registros.
class _Objeto(ctypes.Structure):
    _fields_ = [("tabla", c_void_p)]


_vivos = {}          # dirección -> [objeto, función, cuenta]
_QI = WINFUNCTYPE(c_long, c_void_p, POINTER(GUID), POINTER(c_void_p))
_REF = WINFUNCTYPE(c_ulong, c_void_p)
_INV = WINFUNCTYPE(c_long, c_void_p, c_void_p, c_void_p)


@_QI
def _preguntar(yo, iid, sale):
    g = str(iid[0])
    if g == IUNKNOWN:
        _vivos[yo][2] += 1
        sale[0] = yo
        return 0
    sale[0] = None
    return -2147467262                   # E_NOINTERFACE


@_REF
def _sumar(yo):
    _vivos[yo][2] += 1
    return _vivos[yo][2]


@_REF
def _restar(yo):
    o = _vivos[yo]
    o[2] -= 1
    if o[2] <= 0:
        del _vivos[yo]
    return max(o[2], 0)


@_INV
def _invocar(yo, a, b):
    try:
        _vivos[yo][1](a, b)
    except Exception:                    # una excepción nunca debe salir hacia COM
        traceback.print_exc()
    return 0


_tabla = (c_void_p * 4)(*(ctypes.cast(f, c_void_p).value for f in (_preguntar, _sumar, _restar, _invocar)))


def manejador(f):
    """f(a, b): a = quien avisa (o HRESULT), b = argumentos / resultado / texto."""
    o = _Objeto(ctypes.addressof(_tabla))
    d = ctypes.addressof(o)
    _vivos[d] = [o, f, 0]
    return c_void_p(d)


def al(p, n, f):
    """add_X(manejador, token*)."""
    ficha = c_int64()
    met(p, n, c_void_p, POINTER(c_int64))(manejador(f), byref(ficha))
    return ficha.value


def fallo(a):
    """HRESULT que llega como primer parámetro de un «Completed»."""
    v = (a or 0) & 0xFFFFFFFF
    return v if v & 0x80000000 else 0


def cadena(b):
    return ctypes.wstring_at(b) if b else ""


def crear_entorno(dll, carpeta, listo):
    f = ctypes.WinDLL(str(dll)).CreateCoreWebView2EnvironmentWithOptions
    f.argtypes, f.restype = [c_wchar_p, c_wchar_p, c_void_p, c_void_p], HR
    f(None, str(carpeta), None, manejador(
        lambda hr, env: listo(None if fallo(hr) or not env else guardar(env), fallo(hr))))


def crear_vista(entorno, ventana, perfil, listo, privado=False):
    e10 = pedir(entorno, "Environment10")
    op = leer(e10, 20)                                       # CreateCoreWebView2ControllerOptions
    met(op, 4, c_wchar_p)(perfil)                            # put_ProfileName
    met(op, 6, w.BOOL)(privado)                              # put_IsInPrivateModeEnabled

    def hecho(hr, ctl):
        if fallo(hr) or not ctl:
            return listo(None, None, fallo(hr))
        ctl = guardar(ctl)
        listo(ctl, leer(ctl, 25), 0)                         # get_CoreWebView2

    met(e10, 21, w.HWND, c_void_p, c_void_p)(ventana, op, manejador(hecho))
    soltar(op)
    soltar(e10)


def ejecutar(vista, js, listo=lambda hr, json: None):
    met(vista, 29, c_wchar_p, c_void_p)(js, manejador(lambda hr, t: listo(fallo(hr), cadena(t))))


def cdp(vista, metodo, parametros="{}", listo=lambda hr, json: None):
    met(vista, 36, c_wchar_p, c_wchar_p, c_void_p)(
        metodo, parametros, manejador(lambda hr, t: listo(fallo(hr), cadena(t))))


def ir(vista, url):
    met(vista, 5, c_wchar_p)(url)
