#!/usr/bin/env python3
"""Conversor ARS/USD en la barra de menús de macOS.

Escrito y NO probado en una Mac real (se desarrolló desde Linux, sin acceso
a macOS). Si tira error al correrlo, mandar el traceback completo tal cual
para poder ajustarlo — es la única forma de iterar sin tener la máquina a mano.

Requiere: rumps, pyobjc-framework-Cocoa, requests
    pip3 install -r requirements-macos.txt
"""
import json
import os
import threading

import requests
import rumps
from AppKit import (
    NSBezelStyleRounded,
    NSColor,
    NSFont,
    NSMakeRect,
    NSTextAlignmentRight,
    NSTextField,
    NSButton,
    NSView,
)
from PyObjCTools import AppHelper

CONFIG_DIR = os.path.expanduser("~/Library/Application Support/conversor-tray")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
DEFAULT_CONFIG = {
    "rate_type": "oficial",  # oficial | blue | bolsa | contadoconliqui | mayorista | cripto | tarjeta
    "refresh_seconds": 300,
}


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


def make_label(rect, text, size=11, color=None):
    label = NSTextField.alloc().initWithFrame_(rect)
    label.setStringValue_(text)
    label.setBezeled_(False)
    label.setDrawsBackground_(False)
    label.setEditable_(False)
    label.setSelectable_(False)
    label.setFont_(NSFont.systemFontOfSize_(size))
    if color is not None:
        label.setTextColor_(color)
    return label


def make_entry(rect, text):
    entry = NSTextField.alloc().initWithFrame_(rect)
    entry.setStringValue_(text)
    entry.setAlignment_(NSTextAlignmentRight)
    entry.setFont_(NSFont.systemFontOfSize_(14))
    return entry


class ConversorApp(rumps.App):
    def __init__(self):
        super(ConversorApp, self).__init__("Conversor", title="$", quit_button="Salir")
        self.config = load_config()
        self.rate = None
        self.swapped = False
        self._updating = False

        self._build_view()
        self.refresh_item = rumps.MenuItem("🔁 Actualizar cotización", callback=self._on_refresh_clicked)
        self.menu = [self.custom_item, self.refresh_item]

        self.fetch_rate()
        rumps.Timer(self._on_timer, self.config["refresh_seconds"]).start()

    # ─── UI ──────────────────────────────────────────
    def _build_view(self):
        width, height = 270, 92
        view = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, width, height))

        self.ars_label = make_label(NSMakeRect(14, 62, 110, 16), "Pesos (ARS)")
        self.usd_label = make_label(NSMakeRect(150, 62, 110, 16), "Dólares (USD)")

        self.ars_entry = make_entry(NSMakeRect(14, 36, 100, 22), "1.000")
        self.usd_entry = make_entry(NSMakeRect(150, 36, 100, 22), "0.00")

        self.swap_btn = NSButton.alloc().initWithFrame_(NSMakeRect(122, 34, 28, 24))
        self.swap_btn.setTitle_("⇄")
        self.swap_btn.setBezelStyle_(NSBezelStyleRounded)
        self.swap_btn.setTarget_(self)
        self.swap_btn.setAction_("swapClicked:")

        self.footer = make_label(
            NSMakeRect(14, 10, 240, 16), "", size=10, color=NSColor.secondaryLabelColor()
        )

        for w in (self.ars_label, self.usd_label, self.ars_entry, self.usd_entry, self.swap_btn, self.footer):
            view.addSubview_(w)

        self.ars_entry.setDelegate_(self)
        self.usd_entry.setDelegate_(self)

        self.custom_item = rumps.MenuItem("")
        # Truco documentado de rumps para meter un NSView propio dentro de un
        # ítem de menú (rumps no lo soporta con una API pública de alto nivel).
        self.custom_item._menuitem.setView_(view)

    # ─── Delegate de NSTextField (detecta que el usuario tipeó) ──────
    def controlTextDidChange_(self, notification):
        field = notification.object()
        if field is self.ars_entry:
            self._recalc_from_ars()
        elif field is self.usd_entry:
            self._recalc_from_usd()

    def _recalc_from_ars(self):
        if self._updating:
            return
        self._updating = True
        try:
            val = self._parse_ars(self.ars_entry.stringValue())
            if val is not None and self.rate:
                self.usd_entry.setStringValue_("%.2f" % (val / self.rate))
        finally:
            self._updating = False

    def _recalc_from_usd(self):
        if self._updating:
            return
        self._updating = True
        try:
            val = self._parse(self.usd_entry.stringValue())
            if val is not None and self.rate:
                self.ars_entry.setStringValue_(self._format_ars(val * self.rate))
        finally:
            self._updating = False

    @staticmethod
    def _parse(text):
        text = str(text).strip().replace(",", ".")
        try:
            return float(text)
        except ValueError:
            return None

    @staticmethod
    def _parse_ars(text):
        """Pesos: punto como separador de miles, coma como decimal (formato AR)."""
        text = str(text).strip().replace(".", "").replace(",", ".")
        try:
            return float(text)
        except ValueError:
            return None

    @staticmethod
    def _format_ars(value):
        """9120000 -> '9.120.000' (sin decimales, separador de miles con punto)."""
        return f"{value:,.0f}".replace(",", ".")

    # ─── Swap (click en ⇄) ───────────────────────────
    def swapClicked_(self, sender):
        self.swapped = not self.swapped
        ars_frame, usd_frame = self.ars_entry.frame(), self.usd_entry.frame()
        ars_lbl_frame, usd_lbl_frame = self.ars_label.frame(), self.usd_label.frame()
        self.ars_entry.setFrame_(usd_frame)
        self.usd_entry.setFrame_(ars_frame)
        self.ars_label.setFrame_(usd_lbl_frame)
        self.usd_label.setFrame_(ars_lbl_frame)

        target = self.usd_entry if self.swapped else self.ars_entry
        window = target.window()
        if window is not None:
            window.makeFirstResponder_(target)
            editor = target.currentEditor()
            if editor is not None:
                editor.selectAll_(None)

    # ─── Cotización ──────────────────────────────────
    def _on_refresh_clicked(self, _sender):
        self.fetch_rate()

    def _on_timer(self, _sender):
        self.fetch_rate()

    def fetch_rate(self):
        threading.Thread(target=self._fetch_rate_bg, daemon=True).start()

    def _fetch_rate_bg(self):
        try:
            resp = requests.get(
                f"https://dolarapi.com/v1/dolares/{self.config['rate_type']}", timeout=8
            )
            resp.raise_for_status()
            data = resp.json()
            rate = float(data["venta"])
        except Exception:
            AppHelper.callAfter(self._apply_error)
            return
        AppHelper.callAfter(self._apply_rate, rate)

    def _apply_rate(self, rate):
        self.rate = rate
        tipo = self.config["rate_type"]
        self.footer.setStringValue_(f"1 USD = ${rate:,.2f} ARS · {tipo}")
        self._recalc_from_ars()

    def _apply_error(self):
        self.footer.setStringValue_("No se pudo actualizar la cotización")


def main():
    ensure_config_file()
    ConversorApp().run()


if __name__ == "__main__":
    main()
