"""
Tema visual compartido por las vistas del Sistema de Vacunación.

Centraliza colores, radios y tamaños de botones para toda la aplicación.
"""

import customtkinter as ctk

# Radios de esquina (iguales a los que usa CustomTkinter por defecto)
RADIO = 6
RADIO_NULO = 0

# Verde principal para elementos destacados y pestañas.
PRINCIPAL = "#2CC985"
HOVER = "#0C955A"
BOTON_FONDO = "#0B6E3D"
BOTON_HOVER = "#084C2E"
BOTON_TEXTO = "#FFFFFF"
ANCHO_BOTON = 150
ALTO_BOTON = 42
ANCHO_BOTON_COMPACTO = 92
ALTO_BOTON_COMPACTO = 40

# Variantes para cabeceras, fondos suaves y pestañas sin seleccionar
OSCURO = "#0B6E3D"   # cabeceras de sección y títulos
CLARO = "#DCF6E9"    # fondos suaves (recuadros informativos, pestañas sin seleccionar)
SUAVE = "#EFFBF5"    # hover claro para botones secundarios

# Bordes, fondos de panel y filas alternadas (iguales a CTkFrame por defecto)
BORDE = "#979DA2"
FONDO_PANEL = "gray86"
FILA_ALT = "gray81"

# Texto
TEXTO = "gray10"
TEXTO_SUAVE = "gray40"
TEXTO_PESTANA_INACTIVA = "gray25"  # un poco más claro que TEXTO, para las pestañas sin seleccionar

# Estados de mensajes
OK = "#0C955A"
ERROR = "#C0392B"


class Boton(ctk.CTkButton):
    """Botón de la aplicación con tamaño y colores visuales unificados."""

    def __init__(self, *args, **kwargs):
        compacto = kwargs.pop("compacto", False)
        if isinstance(compacto, tuple):
            ancho_minimo, alto_minimo = compacto
        else:
            ancho_minimo = ANCHO_BOTON_COMPACTO if compacto else ANCHO_BOTON
            alto_minimo = ALTO_BOTON_COMPACTO if compacto else ALTO_BOTON

        kwargs["width"] = max(kwargs.get("width", ancho_minimo), ancho_minimo)
        kwargs["height"] = max(kwargs.get("height", alto_minimo), alto_minimo)
        kwargs["fg_color"] = BOTON_FONDO
        kwargs["hover_color"] = BOTON_HOVER
        kwargs["text_color"] = BOTON_TEXTO
        kwargs["text_color_disabled"] = BOTON_TEXTO
        super().__init__(*args, **kwargs)