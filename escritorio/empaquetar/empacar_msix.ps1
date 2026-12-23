# Crea un .msix con el empaquetador que trae Windows (AppxPackaging.dll). No hace falta el Windows SDK.
#   powershell -File empacar_msix.ps1 -Carpeta <carpeta con AppxManifest.xml> -Salida <archivo.msix>
param([Parameter(Mandatory)][string]$Carpeta, [Parameter(Mandatory)][string]$Salida)
$ErrorActionPreference = 'Stop'
Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;

[StructLayout(LayoutKind.Sequential)]
public struct Ajustes { public int forceZip32; public IntPtr hashMethod; }

[ComImport, Guid("9099e33b-246f-41e4-881a-008eb613f858"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IEscritor {
    void AddPayloadFile([MarshalAs(UnmanagedType.LPWStr)] string nombre, [MarshalAs(UnmanagedType.LPWStr)] string tipo,
                        int compresion, IStream datos);
    void Close(IStream manifiesto);
}

[ComImport, Guid("beb94909-e451-438b-b5a7-d79e767b75d8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IFabrica {
    void CreatePackageWriter(IStream salida, ref Ajustes ajustes, out IEscritor escritor);
    void CreatePackageReader(IStream entrada, [MarshalAs(UnmanagedType.IUnknown)] out object lector);
}

public static class Empacador {
    [DllImport("shlwapi.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    static extern void SHCreateStreamOnFileEx(string ruta, uint modo, uint atributos, bool crear, IntPtr nada, out IStream s);
    [DllImport("urlmon.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    static extern void CreateUri(string uri, uint banderas, IntPtr reservado, out IntPtr resultado);

    static IStream Abrir(string ruta, bool crear) {
        IStream s;
        SHCreateStreamOnFileEx(ruta, crear ? 0x1012u : 0x20u, 0x80, crear, IntPtr.Zero, out s);
        return s;
    }
    static IFabrica Fabrica() {
        return (IFabrica)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("5842a140-ff9f-4166-8f5c-62f5b7b0c781")));
    }
    static string Tipo(string ruta) {
        switch (Path.GetExtension(ruta).ToLowerInvariant()) {
            case ".png": return "image/png";
            case ".html": return "text/html";
            case ".css": return "text/css";
            case ".js": return "application/javascript";
            case ".exe": case ".dll": case ".pyd": return "application/x-msdownload";
            default: return "application/octet-stream";
        }
    }
    public static int Crear(string carpeta, string salida) {
        carpeta = Path.GetFullPath(carpeta).TrimEnd('\\') + "\\";
        var ajustes = new Ajustes();
        CreateUri("http://www.w3.org/2001/04/xmlenc#sha256", 1, IntPtr.Zero, out ajustes.hashMethod);
        IStream destino = Abrir(salida, true);
        IEscritor w;
        Fabrica().CreatePackageWriter(destino, ref ajustes, out w);
        int n = 0;
        foreach (string f in Directory.GetFiles(carpeta, "*", SearchOption.AllDirectories)) {
            string nombre = f.Substring(carpeta.Length);
            if (nombre.Equals("AppxManifest.xml", StringComparison.OrdinalIgnoreCase)) continue;
            IStream s = Abrir(f, false);
            w.AddPayloadFile(nombre, Tipo(f), f.EndsWith(".png") ? 0 : 1, s);
            Marshal.ReleaseComObject(s);
            n++;
        }
        IStream m = Abrir(carpeta + "AppxManifest.xml", false);
        w.Close(m);
        Marshal.ReleaseComObject(m);
        Marshal.ReleaseComObject(w);
        destino.Commit(0);
        Marshal.ReleaseComObject(destino);
        Marshal.Release(ajustes.hashMethod);
        return n;
    }
    // Windows vuelve a abrir el paquete y revisa su manifiesto y sus índices.
    public static void Comprobar(string ruta) {
        object lector;
        IStream s = Abrir(ruta, false);
        Fabrica().CreatePackageReader(s, out lector);
        Marshal.ReleaseComObject(lector);
        Marshal.ReleaseComObject(s);
    }
}
'@
$n = [Empacador]::Crear($Carpeta, $Salida)
[Empacador]::Comprobar($Salida)
"$n archivos empaquetados y revisados por Windows"
