# Conversor ARS/USD Tray

Conversor de pesos argentinos a dólares en la bandeja del sistema (Linux/XFCE).
Click en el ícono abre un widget con dos campos — Pesos (ARS) y Dólares (USD) —
que convierten en vivo en cualquier dirección, usando la cotización del dólar
oficial (el mismo tipo de cambio que muestra Google Finance para AR).

## Fuente de la cotización

[dolarapi.com](https://dolarapi.com) — API pública y gratuita, sin necesidad
de scrapear Google Finance (que no tiene API y le puede cambiar el HTML sin
aviso). Usa el valor "venta" del dólar oficial por defecto.

## Instalación

Requiere Python 3 + GTK3 (ya vienen instalados en Kali/XFCE):

```bash
pip install -r requirements.txt
python3 conversor.py
```

Si falta algún binding de sistema (`gi`, `cairo`), en Debian/Kali:

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0
```

## Uso

- **Click izquierdo** en el ícono ($ verde): abre/cierra el widget
- Escribís en cualquiera de los dos campos, el otro se actualiza solo
- **Click derecho**: menú con "🔁 Actualizar cotización" y "Salir"
- `Esc` o click afuera del widget: lo cierra

## Configuración

`~/.config/conversor-tray/config.json` (se crea solo la primera vez):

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

## Notas técnicas

- Usa `Gtk.StatusIcon` (protocolo de bandeja X11/XEMBED clásico) en vez de
  AppIndicator/SNI — es la API que soporta el evento de click izquierdo para
  abrir/cerrar una ventana propia; AppIndicator solo soporta menús. Deprecada
  en GTK3 pero funcional en cualquier sesión X11 (no Wayland).
- El ícono ($ verde sobre círculo oscuro) se dibuja en runtime con Cairo, sin
  depender de ningún tema de íconos del sistema.
