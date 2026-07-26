#!/usr/bin/env python3
"""Conversor ARS/USD en la bandeja del sistema.

Ícono en la bandeja: click izquierdo abre/cierra un widget flotante con dos
campos (Pesos / Dólares) que convierten en vivo usando la cotización del
dólar oficial (misma fuente que usa Google Finance para AR: mercado
oficial/mayorista), consultada a dolarapi.com.
"""
import json
import math
import os
import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: E402

import requests  # noqa: E402

CONFIG_DIR = os.path.expanduser("~/.config/conversor-tray")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")

DEFAULT_CONFIG = {
    "rate_type": "oficial",  # oficial | blue | mep | ccl | cripto | tarjeta
    "refresh_seconds": 300,
}

CSS = b"""
.conversor-box {
    background-color: #12161c;
    border-radius: 14px;
    border: 1px solid #262d38;
}
.field-label {
    color: #8b93a1;
    font-size: 10.5px;
}
.entry-wrap {
    background-color: #1b2129;
    border-radius: 8px;
    border: 1px solid #2a3138;
}
.prefix {
    color: #43c35a;
    font-weight: bold;
    padding-left: 8px;
}
.conv-entry {
    background: transparent;
    color: #f2f2f2;
    border: none;
    box-shadow: none;
    font-size: 15px;
    min-width: 90px;
}
.conv-entry:focus {
    outline: none;
    box-shadow: none;
}
.arrow {
    color: #43c35a;
    font-size: 15px;
    background: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    padding: 0 4px;
    min-width: 0;
    min-height: 0;
}
.arrow:hover {
    color: #6ee387;
}
.rate-footer {
    color: #6b7280;
    font-size: 9.5px;
}
"""


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH) as f:
                cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


def ensure_config_file():
    os.makedirs(CONFIG_DIR, exist_ok=True)
    if not os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "w") as f:
            json.dump(DEFAULT_CONFIG, f, indent=2)


def make_icon_pixbuf(size=22):
    """Dibuja un ícono $ verde sobre fondo oscuro, sin depender de un tema de íconos."""
    surface = None
    import cairo

    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    ctx = cairo.Context(surface)

    ctx.set_source_rgba(0.09, 0.11, 0.14, 1)
    ctx.arc(size / 2, size / 2, size / 2, 0, 2 * math.pi)
    ctx.fill()

    ctx.set_source_rgba(0.26, 0.76, 0.35, 1)
    ctx.select_font_face("sans-serif", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size * 0.62)
    text = "$"
    extents = ctx.text_extents(text)
    ctx.move_to(size / 2 - extents.width / 2 - extents.x_bearing,
                size / 2 - extents.height / 2 - extents.y_bearing)
    ctx.show_text(text)

    w, h = surface.get_width(), surface.get_height()
    stride = surface.get_stride()
    data = surface.get_data()
    return GdkPixbuf.Pixbuf.new_from_data(
        bytes(data), GdkPixbuf.Colorspace.RGB, True, 8, w, h, stride
    )


class ConversorApp:
    def __init__(self):
        self.config = load_config()
        self.rate = None
        self.rate_updated_at = None
        self.window = None
        self.ars_entry = None
        self.usd_entry = None
        self.footer_label = None
        self._updating = False

        self._apply_css()

        self.status_icon = Gtk.StatusIcon()
        self.status_icon.set_from_pixbuf(make_icon_pixbuf())
        self.status_icon.set_tooltip_text("Conversor ARS/USD — cargando cotización...")
        self.status_icon.connect("activate", self.on_icon_click)
        self.status_icon.connect("popup-menu", self.on_icon_right_click)

        self.fetch_rate_async()
        GLib.timeout_add_seconds(self.config["refresh_seconds"], self._periodic_refresh)

    # ─── Cotización ──────────────────────────────────
    def fetch_rate_async(self):
        threading.Thread(target=self._fetch_rate, daemon=True).start()

    def _fetch_rate(self):
        try:
            resp = requests.get(
                f"https://dolarapi.com/v1/dolares/{self.config['rate_type']}", timeout=8
            )
            resp.raise_for_status()
            data = resp.json()
            new_rate = float(data["venta"])
            fecha = data.get("fechaActualizacion", "")
        except Exception as e:
            GLib.idle_add(self._on_rate_error, str(e))
            return
        GLib.idle_add(self._on_rate_updated, new_rate, fecha)

    def _on_rate_updated(self, new_rate, fecha):
        self.rate = new_rate
        self.rate_updated_at = fecha
        tipo = self.config["rate_type"]
        self.status_icon.set_tooltip_text(f"1 USD = ${self.rate:,.2f} ARS ({tipo})")
        if self.footer_label:
            self.footer_label.set_text(f"1 USD = ${self.rate:,.2f} ARS · {tipo}")
        if self.ars_entry is not None:
            self._recalc_from_ars()
        return False

    def _on_rate_error(self, msg):
        self.status_icon.set_tooltip_text("Conversor ARS/USD — error al consultar cotización")
        if self.footer_label:
            self.footer_label.set_text("No se pudo actualizar la cotización")
        return False

    def _periodic_refresh(self):
        self.fetch_rate_async()
        return True

    # ─── Ícono / ventana ─────────────────────────────
    def on_icon_click(self, icon):
        if self.window is None:
            self._build_window()
        if self.window.get_visible():
            self.window.hide()
        else:
            self._position_window()
            self.window.show_all()
            self.window.present()

    def on_icon_right_click(self, icon, button, activate_time):
        menu = Gtk.Menu()

        refresh_item = Gtk.MenuItem(label="🔁 Actualizar cotización")
        refresh_item.connect("activate", lambda *_: self.fetch_rate_async())
        menu.append(refresh_item)

        quit_item = Gtk.MenuItem(label="Salir")
        quit_item.connect("activate", lambda *_: Gtk.main_quit())
        menu.append(quit_item)

        menu.show_all()
        menu.popup(None, None, Gtk.StatusIcon.position_menu, icon, button, activate_time)

    def _position_window(self):
        try:
            ok, screen, rect, orientation = self.status_icon.get_geometry()
        except (ValueError, TypeError):
            ok = False
        self.window.realize()
        win_w, win_h = self.window.get_size()
        if ok:
            x = rect.x + rect.width // 2 - win_w // 2
            y = rect.y + rect.height
            monitor_h = Gdk.Screen.get_default().get_height()
            if y + win_h > monitor_h:
                y = rect.y - win_h
        else:
            screen_geo = Gdk.Screen.get_default()
            x = screen_geo.get_width() - win_w - 20
            y = screen_geo.get_height() - win_h - 50
        self.window.move(max(x, 0), max(y, 0))

    def _build_window(self):
        win = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        win.set_decorated(False)
        win.set_skip_taskbar_hint(True)
        win.set_skip_pager_hint(True)
        win.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        win.set_keep_above(True)
        win.set_resizable(False)
        win.connect("focus-out-event", lambda *_: win.hide())
        win.connect("delete-event", self._on_delete)
        win.connect("key-press-event", self._on_key_press)

        outer = Gtk.EventBox()
        outer.get_style_context().add_class("conversor-box")

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        vbox.set_border_width(14)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)

        self.ars_col, self.ars_entry = self._build_field("Pesos (ARS)")
        arrow = Gtk.Button(label="⇄")
        arrow.set_relief(Gtk.ReliefStyle.NONE)
        arrow.set_focus_on_click(False)
        arrow.set_tooltip_text("Invertir orden (pesos ↔ dólares)")
        arrow.get_style_context().add_class("arrow")
        arrow.connect("clicked", self._on_swap_clicked)
        self.usd_col, self.usd_entry = self._build_field("Dólares (USD)")

        self.row = row
        self._swapped = False
        row.pack_start(self.ars_col, False, False, 0)
        row.pack_start(arrow, False, False, 0)
        row.pack_start(self.usd_col, False, False, 0)

        self.footer_label = Gtk.Label(label="")
        self.footer_label.get_style_context().add_class("rate-footer")
        self.footer_label.set_halign(Gtk.Align.START)
        if self.rate:
            tipo = self.config["rate_type"]
            self.footer_label.set_text(f"1 USD = ${self.rate:,.2f} ARS · {tipo}")

        vbox.pack_start(row, False, False, 0)
        vbox.pack_start(self.footer_label, False, False, 0)

        outer.add(vbox)
        win.add(outer)

        self.ars_entry.set_text("1.000")
        self.ars_entry.connect("changed", self._on_ars_changed)
        self.usd_entry.connect("changed", self._on_usd_changed)

        self.window = win
        self._recalc_from_ars()

    def _on_swap_clicked(self, _button):
        self._swapped = not self._swapped
        first, second = (self.usd_col, self.ars_col) if self._swapped else (self.ars_col, self.usd_col)
        self.row.reorder_child(first, 0)
        self.row.reorder_child(second, 2)
        active_entry = self.usd_entry if self._swapped else self.ars_entry
        active_entry.grab_focus()
        active_entry.select_region(0, -1)

    def _build_field(self, label_text):
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        label = Gtk.Label(label=label_text)
        label.get_style_context().add_class("field-label")
        label.set_halign(Gtk.Align.START)

        entry_wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        entry_wrap.get_style_context().add_class("entry-wrap")
        prefix = Gtk.Label(label="$")
        prefix.get_style_context().add_class("prefix")
        entry = Gtk.Entry()
        entry.set_width_chars(9)
        entry.set_alignment(1.0)
        entry.get_style_context().add_class("conv-entry")
        entry.set_has_frame(False)

        entry_wrap.pack_start(prefix, False, False, 0)
        entry_wrap.pack_start(entry, True, True, 4)

        col.pack_start(label, False, False, 0)
        col.pack_start(entry_wrap, False, False, 0)
        return col, entry

    def _on_delete(self, *_args):
        self.window.hide()
        return True

    def _on_key_press(self, widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self.window.hide()
        return False

    # ─── Conversión ──────────────────────────────────
    @staticmethod
    def _parse_number(text):
        text = text.strip().replace(",", ".")
        try:
            return float(text)
        except ValueError:
            return None

    @staticmethod
    def _parse_ars(text):
        """Pesos: punto como separador de miles, coma como decimal (formato AR)."""
        text = text.strip().replace(".", "").replace(",", ".")
        try:
            return float(text)
        except ValueError:
            return None

    @staticmethod
    def _format_ars(value):
        """9120000 -> '9.120.000' (sin decimales, separador de miles con punto)."""
        return f"{value:,.0f}".replace(",", ".")

    def _on_ars_changed(self, entry):
        if self._updating:
            return
        self._updating = True
        try:
            val = self._parse_ars(entry.get_text())
            if val is not None and self.rate:
                self.usd_entry.set_text(f"{val / self.rate:.2f}")
        finally:
            self._updating = False

    def _on_usd_changed(self, entry):
        if self._updating:
            return
        self._updating = True
        try:
            val = self._parse_number(entry.get_text())
            if val is not None and self.rate:
                self.ars_entry.set_text(self._format_ars(val * self.rate))
        finally:
            self._updating = False

    def _recalc_from_ars(self):
        if self.ars_entry is not None:
            self._on_ars_changed(self.ars_entry)

    def _apply_css(self):
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )


def main():
    ensure_config_file()
    ConversorApp()
    Gtk.main()


if __name__ == "__main__":
    main()
