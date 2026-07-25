# Conversor ARS/USD Tray

Conversor de pesos argentinos a dólares en la bandeja del sistema.
Click en el ícono abre un widget con dos campos — Pesos (ARS) y Dólares (USD) —
que convierten en vivo en cualquier dirección, usando la cotización del dólar
oficial (el mismo tipo de cambio que muestra Google Finance para AR).

- **Linux (XFCE)**: `conversor.py` — probado y funcionando.
- **macOS**: `conversor_macos.py` — escrito desde Linux sin acceso a una Mac
  real, **sin probar todavía**. Si tira error al correrlo, mandar el
  traceback completo para poder ajustarlo.

## Fuente de la cotización

[dolarapi.com](https://dolarapi.com) — API pública y gratuita, sin necesidad
de scrapear Google Finance (que no tiene API y le puede cambiar el HTML sin
aviso). Usa el valor "venta" del dólar oficial por defecto.

## Instalación — Linux

Requiere Python 3 + GTK3 (ya vienen instalados en Kali/XFCE):

```bash
pip install -r requirements.txt
python3 conversor.py
```

Si falta algún binding de sistema (`gi`, `cairo`), en Debian/Kali:

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0
```

## Instalación — macOS

```bash
pip3 install -r requirements-macos.txt
python3 conversor_macos.py
```

Necesita Xcode Command Line Tools instaladas (`xcode-select --install`) para
que `pip3` pueda compilar `pyobjc-framework-Cocoa` si no hay wheels
precompiladas para tu versión de macOS/Python.

## Uso

- **Click izquierdo** en el ícono ($ verde): abre/cierra el widget (en macOS,
  se despliega como el resto de la barra de menús — hace click y aparece)
- Escribís en cualquiera de los dos campos, el otro se actualiza solo
- **Click en ⇄**: invierte cuál campo queda primero, con el texto
  seleccionado para tipear encima
- **Linux** — click derecho: menú con "🔁 Actualizar cotización" y "Salir".
  `Esc` o click afuera del widget lo cierra
- **macOS** — el menú desplegable ya trae "🔁 Actualizar cotización" y
  "Salir" debajo de los campos

## Configuración

- Linux: `~/.config/conversor-tray/config.json`
- macOS: `~/Library/Application Support/conversor-tray/config.json`

(se crea solo la primera vez que corre):

```json
{
  "rate_type": "oficial",
  "refresh_seconds": 300
}
```

`rate_type` acepta cualquier casa que liste dolarapi: `oficial`, `blue`,
`bolsa` (MEP), `contadoconliqui` (CCL), `mayorista`, `cripto`, `tarjeta`.
`refresh_seconds` es cada cuánto se refresca la cotización en segundo plano
(300 = 5 minutos).

## Autostart en Linux (XFCE)

Para que arranque sola en cada inicio de sesión:

```bash
cp conversor-tray.desktop ~/.config/autostart/
sed -i "s#/home/TU_USUARIO#$HOME#" ~/.config/autostart/conversor-tray.desktop
```

## Autostart en macOS (launchd)

```bash
cp com.keoni80.conversor-tray.plist ~/Library/LaunchAgents/
sed -i '' "s#/Users/TU_USUARIO#$HOME#" ~/Library/LaunchAgents/com.keoni80.conversor-tray.plist
launchctl load ~/Library/LaunchAgents/com.keoni80.conversor-tray.plist
```

Para probar sin reiniciar sesión, ese mismo `launchctl load` ya la arranca.
Si algo falla, el log queda en `/tmp/conversor-tray.log` (mandarlo si hay
error). Para sacarla del autostart: `launchctl unload ~/Library/LaunchAgents/com.keoni80.conversor-tray.plist`.

## Notas técnicas

- **Linux**: usa `Gtk.StatusIcon` (protocolo de bandeja X11/XEMBED clásico)
  en vez de AppIndicator/SNI — es la API que soporta el evento de click
  izquierdo para abrir/cerrar una ventana propia; AppIndicator solo soporta
  menús. Deprecada en GTK3 pero funcional en cualquier sesión X11 (no
  Wayland). El ícono ($ verde sobre círculo oscuro) se dibuja en runtime con
  Cairo, sin depender de ningún tema de íconos del sistema.
- **macOS**: usa [rumps](https://github.com/jaredks/rumps) (wrapper de
  PyObjC para apps de barra de menús) con un `NSView` propio embebido en un
  ítem de menú — es un truco que accede al `NSMenuItem` interno de rumps
  (`item._menuitem.setView_(...)`) porque rumps no expone una API pública
  para eso. **Sin probar en una Mac real** — puede necesitar ajustes en el
  posicionamiento del foco al hacer swap (`makeFirstResponder_`) o en el
  tamaño del ítem custom del menú.
