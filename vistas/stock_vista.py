"""
Vista de Stock
"""

from datetime import date, datetime
import sqlite3
from tkinter import messagebox

import customtkinter as ctk

from modelos.ampolla import (
    crear_ampolla,
    listar_ampollas_por_vacunatorio,
    obtener_stock_por_vacunatorio,
)
from modelos.lote import crear_lote
from modelos.stock import (
    ajustar_stock_manual,
    contar_ampollas_detalle,
    listar_ampollas_detalle,
    listar_stock_por_vacunatorio,
    obtener_resumen_stock,
)
from modelos.lote import listar_lotes
from modelos.vacuna import listar_vacunas
from modelos.vacunatorio import listar_vacunatorios, obtener_vacunatorio_central
from vistas import tema


class FrameStock(ctk.CTkFrame):
    TAMANO_PAGINA_DETALLE = 50

    def __init__(self, master, usuario_logueado=None):
        super().__init__(master, fg_color="transparent")
        self.usuario_logueado = usuario_logueado
        self.pagina_detalle = 0
        self.total_paginas_detalle = 1
        self.total_ampollas_detalle = 0
        self.vacunas = list(listar_vacunas())
        self.vacunatorios = list(listar_vacunatorios())
        self.mapa_vacunatorios = {v["nombre"]: v["id_vacunatorio"] for v in self.vacunatorios}
        self.datos_disponibles = bool(self.vacunas and self.vacunatorios)
        self._construir_widgets()
        if self.datos_disponibles:
            self._cargar_stock()

    def _actualizar_color_texto_pestanas(self):
        botones = self.pestanas._segmented_button._buttons_dict
        seleccionada = self.pestanas.get()
        for nombre, boton in botones.items():
            boton.configure(
                text_color=(
                    "white" if nombre == seleccionada
                    else tema.TEXTO_PESTANA_INACTIVA
                )
            )

    # ------------------------------------------------------------------
    # Construcción de la interfaz
    # ------------------------------------------------------------------
    def _construir_widgets(self):
        cabecera = ctk.CTkFrame(self, fg_color="transparent")
        cabecera.pack(fill="x", padx=4, pady=(0, 8))

        franja = ctk.CTkFrame(
            cabecera, height=4, corner_radius=tema.RADIO_NULO, fg_color=tema.PRINCIPAL
        )
        franja.pack(fill="x", pady=(0, 10))

        fila_titulo = ctk.CTkFrame(cabecera, fg_color="transparent")
        fila_titulo.pack(fill="x")

        ctk.CTkLabel(
            fila_titulo,
            text="Stock de vacunas",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=tema.OSCURO,
            anchor="w",
        ).pack(side="left")

        ctk.CTkLabel(
            fila_titulo,
            text="Vacunas cargadas y ampollas disponibles",
            font=ctk.CTkFont(size=12),
            text_color=tema.TEXTO_SUAVE,
            anchor="e",
        ).pack(side="right")

        if not self.datos_disponibles:
            ctk.CTkLabel(
                self,
                text="Necesitás tener al menos una vacuna y un vacunatorio cargados para usar esta pantalla.",
                justify="left",
            ).pack(pady=40, padx=10, anchor="w")
            return

        barra_filtro = ctk.CTkFrame(
            self,
            fg_color=tema.CLARO,
            corner_radius=tema.RADIO,
            border_width=1,
            border_color=tema.BORDE,
        )
        barra_filtro.pack(fill="x", padx=2, pady=(0, 10))

        ctk.CTkLabel(
            barra_filtro,
            text="Vacunatorio:",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=tema.OSCURO,
        ).pack(side="left", padx=(14, 8), pady=10)

        nombres_vacunatorios = ["Todos"] + [v["nombre"] for v in self.vacunatorios]
        self.selector_vacunatorio = ctk.CTkOptionMenu(
            barra_filtro,
            values=nombres_vacunatorios,
            fg_color=tema.PRINCIPAL,
            button_color=tema.PRINCIPAL,
            button_hover_color=tema.HOVER,
            command=lambda _seleccion: self._cargar_stock(),
        )
        self.selector_vacunatorio.set(self._vacunatorio_por_defecto(nombres_vacunatorios))
        self.selector_vacunatorio.pack(side="left", pady=8)

        tema.Boton(
            barra_filtro,
            text="Ajustar stock manualmente",
            width=180,
            height=30,
            corner_radius=tema.RADIO,
            command=self._abrir_ajuste_stock,
        ).pack(side="right", padx=(0, 10), pady=8)

        tema.Boton(
            barra_filtro,
            text="Actualizar",
            width=110,
            height=30,
            corner_radius=tema.RADIO,
            fg_color=tema.OSCURO,
            hover_color=tema.HOVER,
            command=self._cargar_stock,
        ).pack(side="right", padx=14, pady=8)

        self.marco_resumen = ctk.CTkFrame(self, fg_color="transparent")
        self.marco_resumen.pack(fill="x", padx=2, pady=(0, 10))
        self.marco_resumen.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.tarjeta_vacunas = self._tarjeta_resumen(self.marco_resumen, 0, "Vacunas con stock")
        self.tarjeta_ampollas = self._tarjeta_resumen(self.marco_resumen, 1, "Ampollas disponibles")
        self.tarjeta_dosis = self._tarjeta_resumen(self.marco_resumen, 2, "Dosis disponibles")
        self.tarjeta_vencidas = self._tarjeta_resumen(
            self.marco_resumen, 3, "Dosis vencidas"
        )

        self.pestanas = ctk.CTkTabview(
            self,
            corner_radius=tema.RADIO,
            border_width=1,
            border_color=tema.BORDE,
            segmented_button_selected_color=tema.PRINCIPAL,
            segmented_button_selected_hover_color=tema.HOVER,
            segmented_button_unselected_color=tema.CLARO,
            segmented_button_unselected_hover_color=tema.HOVER,
            text_color=tema.TEXTO,
            text_color_disabled=tema.TEXTO_SUAVE,
            command=self._actualizar_color_texto_pestanas,
        )
        self.pestanas.pack(fill="both", expand=True, padx=2, pady=2)

        self.tab_resumen = self.pestanas.add("Stock por vacuna")
        self.tab_comparativa = self.pestanas.add("Stock por vacunatorio")
        self.tab_detalle = self.pestanas.add("Detalle de ampollas")
        self._actualizar_color_texto_pestanas()

        self.lista_resumen = ctk.CTkScrollableFrame(self.tab_resumen, fg_color="transparent")
        self.lista_resumen.pack(fill="both", expand=True, padx=4, pady=4)

        self.marco_comparativa = ctk.CTkScrollableFrame(self.tab_comparativa, fg_color="transparent")
        self.marco_comparativa.pack(fill="both", expand=True, padx=10, pady=10)

        self.lista_detalle = ctk.CTkScrollableFrame(self.tab_detalle, fg_color="transparent")
        self.lista_detalle.pack(fill="both", expand=True, padx=4, pady=4)

        self.marco_paginacion_detalle = ctk.CTkFrame(
            self.tab_detalle,
            fg_color="transparent",
        )
        self.marco_paginacion_detalle.pack(fill="x", padx=8, pady=(0, 8))
        self.boton_pagina_anterior = ctk.CTkButton(
            self.marco_paginacion_detalle,
            text="Anterior",
            width=100,
            command=lambda: self._cambiar_pagina_detalle(-1),
        )
        self.boton_pagina_anterior.pack(side="left")
        self.etiqueta_paginacion_detalle = ctk.CTkLabel(
            self.marco_paginacion_detalle,
            text="",
        )
        self.etiqueta_paginacion_detalle.pack(side="left", expand=True)
        self.boton_pagina_siguiente = ctk.CTkButton(
            self.marco_paginacion_detalle,
            text="Siguiente",
            width=100,
            command=lambda: self._cambiar_pagina_detalle(1),
        )
        self.boton_pagina_siguiente.pack(side="right")

        self._refrescar_comparativa()

    # ------------------------------------------------------------------
    # Tab: comparativa por vacunatorio (para saber quién puede cubrir
    # un faltante de una vacuna puntual)
    # ------------------------------------------------------------------
    def _id_vacuna_por_nombre(self, nombre):
        for vacuna in self.vacunas:
            if vacuna["nombre"] == nombre:
                return vacuna["id_vacuna"]
        return None

    def _refrescar_comparativa(self, nombre_vacuna=None):
        if not hasattr(self, "combo_vacuna_comparativa"):
            fila = ctk.CTkFrame(self.marco_comparativa, fg_color="transparent")
            fila.pack(fill="x", pady=(10, 15), padx=10)

            ctk.CTkLabel(fila, text="Vacuna:").pack(side="left", padx=(0, 10))
            self.combo_vacuna_comparativa = ctk.CTkComboBox(
                fila,
                values=[v["nombre"] for v in self.vacunas],
                command=self._refrescar_comparativa,
                state="readonly",
                width=280,
            )
            self.combo_vacuna_comparativa.pack(side="left")
            self.combo_vacuna_comparativa.set(self.vacunas[0]["nombre"])

            self.resultados_comparativa = ctk.CTkFrame(
                self.marco_comparativa, fg_color="transparent"
            )
            self.resultados_comparativa.pack(fill="x")

        if nombre_vacuna is None:
            nombre_vacuna = self.combo_vacuna_comparativa.get()
        for widget in self.resultados_comparativa.winfo_children():
            widget.destroy()

        id_vacuna = self._id_vacuna_por_nombre(nombre_vacuna)
        if id_vacuna is None:
            return

        filas = obtener_stock_por_vacunatorio(id_vacuna)

        encabezado = ctk.CTkFrame(
            self.resultados_comparativa, fg_color="transparent"
        )
        encabezado.pack(fill="x", pady=(0, 5))
        ctk.CTkLabel(encabezado, text="Vacunatorio", font=ctk.CTkFont(weight="bold")).pack(
            side="left", padx=10
        )
        ctk.CTkLabel(
            encabezado,
            text="Ampollas disponibles · Dosis disponibles",
            font=ctk.CTkFont(weight="bold"),
        ).pack(side="right", padx=10)

        for fila_stock in filas:
            fila_widget = ctk.CTkFrame(self.resultados_comparativa)
            fila_widget.pack(fill="x", pady=2)
            ctk.CTkLabel(fila_widget, text=fila_stock["nombre"]).pack(side="left", padx=10, pady=6)

            ampollas = fila_stock["ampollas_disponibles"]
            dosis = fila_stock["dosis_disponibles"]
            color = "#b3261e" if ampollas == 0 else None
            ctk.CTkLabel(
                fila_widget,
                text=f"{ampollas} ampollas · {dosis} dosis",
                text_color=color,
            ).pack(side="right", padx=10, pady=6)

    # ------------------------------------------------------------------
    # Tab: alta de nuevo stock (siempre al vacunatorio central)
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Resumen principal y carga de datos (Stock por vacuna + Detalle)
    # ------------------------------------------------------------------
    def _vacunatorio_por_defecto(self, nombres_vacunatorios):
        if self.usuario_logueado is not None:
            for vacunatorio in self.vacunatorios:
                if vacunatorio["id_vacunatorio"] == self.usuario_logueado["id_vacunatorio"]:
                    return vacunatorio["nombre"]
        return nombres_vacunatorios[0] if nombres_vacunatorios else ""

    def _tarjeta_resumen(self, padre, columna, titulo):
        tarjeta = ctk.CTkFrame(
            padre,
            fg_color=tema.FONDO_PANEL,
            corner_radius=tema.RADIO,
            border_width=1,
            border_color=tema.BORDE,
        )
        tarjeta.grid(row=0, column=columna, sticky="nsew", padx=(0 if columna == 0 else 6, 0))

        ctk.CTkLabel(
            tarjeta,
            text=titulo,
            font=ctk.CTkFont(size=12),
            text_color=tema.TEXTO_SUAVE,
        ).pack(anchor="w", padx=14, pady=(10, 0))

        etiqueta_valor = ctk.CTkLabel(
            tarjeta,
            text="0",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=tema.OSCURO,
        )
        etiqueta_valor.pack(anchor="w", padx=14, pady=(0, 12))
        return etiqueta_valor

    def _encabezado(self, padre, columnas):
        fila = ctk.CTkFrame(padre, fg_color=tema.OSCURO, corner_radius=tema.RADIO, height=34)
        fila.pack(fill="x", pady=(0, 4))
        fila.pack_propagate(False)

        for texto, peso in columnas:
            ctk.CTkLabel(
                fila,
                text=texto,
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="white",
                anchor="w",
            ).pack(side="left", fill="x", expand=(peso > 0), padx=10, pady=6)

    def _fila(self, padre, valores, alterna=False, color_texto=None):
        fila = ctk.CTkFrame(
            padre,
            fg_color=tema.FILA_ALT if alterna else tema.FONDO_PANEL,
            corner_radius=tema.RADIO,
            border_width=1,
            border_color=tema.BORDE,
            height=36,
        )
        fila.pack(fill="x", pady=1)
        fila.pack_propagate(False)

        for valor in valores:
            ctk.CTkLabel(
                fila,
                text=str(valor),
                font=ctk.CTkFont(size=12),
                text_color=color_texto or tema.TEXTO,
                anchor="w",
            ).pack(side="left", fill="x", expand=True, padx=10, pady=6)

    def _vacio(self, padre, mensaje):
        ctk.CTkLabel(
            padre,
            text=mensaje,
            font=ctk.CTkFont(size=13),
            text_color=tema.TEXTO_SUAVE,
        ).pack(pady=40)

    def _limpiar_contenedor(self, contenedor):
        for widget in contenedor.winfo_children():
            widget.destroy()

    def _id_vacunatorio_seleccionado(self):
        nombre = self.selector_vacunatorio.get()
        return self.mapa_vacunatorios.get(nombre)

    def _abrir_ajuste_stock(self):
        modal = VentanaAjusteStock(
            self,
            self.usuario_logueado,
            al_guardar=self._cargar_stock,
        )
        modal.grab_set()

    def _cambiar_pagina_detalle(self, desplazamiento):
        self._cargar_stock(self.pagina_detalle + desplazamiento)

    def _actualizar_paginacion_detalle(self):
        if self.total_ampollas_detalle == 0:
            texto = "No hay ampollas con stock para este filtro."
        else:
            texto = (
                f"Página {self.pagina_detalle + 1} de {self.total_paginas_detalle}"
                f" · {self.total_ampollas_detalle} ampollas"
            )
        self.etiqueta_paginacion_detalle.configure(text=texto)
        self.boton_pagina_anterior.configure(
            state="normal" if self.pagina_detalle > 0 else "disabled"
        )
        self.boton_pagina_siguiente.configure(
            state=(
                "normal"
                if self.pagina_detalle + 1 < self.total_paginas_detalle
                else "disabled"
            )
        )

    def _cargar_stock(self, pagina=0):
        id_vacunatorio = self._id_vacunatorio_seleccionado()

        resumen_numerico = obtener_resumen_stock(id_vacunatorio)
        self.tarjeta_vacunas.configure(text=str(resumen_numerico["vacunas_con_stock"]))
        self.tarjeta_ampollas.configure(text=str(resumen_numerico["ampollas_con_stock"]))
        self.tarjeta_dosis.configure(text=str(resumen_numerico["dosis_disponibles"]))
        self.tarjeta_vencidas.configure(text=str(resumen_numerico["dosis_vencidas"]))

        self._limpiar_contenedor(self.lista_resumen)
        filas = listar_stock_por_vacunatorio(id_vacunatorio)

        columnas = (
            ("Vacuna", 1),
            ("Fabricante", 1),
            ("Ampollas", 1),
            ("Dosis disponibles", 1),
            ("Dosis vencidas", 1),
            ("Próximo vencimiento", 1),
        )

        if not filas:
            self._vacio(self.lista_resumen, "No hay stock cargado para este filtro.")
        else:
            self._encabezado(self.lista_resumen, columnas)
            hoy = date.today().isoformat()
            for i, fila in enumerate(filas):
                vencimiento = fila["proximo_vencimiento"] or "-"
                color = tema.ERROR if (vencimiento != "-" and vencimiento < hoy) else None
                if color is not None:
                    vencimiento = "Vencidas"
                self._fila(
                    self.lista_resumen,
                    (
                        fila["nombre_vacuna"],
                        fila["fabricante"] or "-",
                        fila["cantidad_ampollas"],
                        fila["dosis_disponibles"],
                        fila["dosis_vencidas"],
                        vencimiento,
                    ),
                    alterna=i % 2 == 1,
                    color_texto=color,
                )

        self._limpiar_contenedor(self.lista_detalle)
        self.total_ampollas_detalle = contar_ampollas_detalle(
            id_vacunatorio=id_vacunatorio
        )
        tamano_pagina = self.TAMANO_PAGINA_DETALLE
        self.total_paginas_detalle = max(
            1,
            (self.total_ampollas_detalle + tamano_pagina - 1) // tamano_pagina,
        )
        self.pagina_detalle = min(max(pagina, 0), self.total_paginas_detalle - 1)
        ampollas = listar_ampollas_detalle(
            id_vacunatorio=id_vacunatorio,
            limite=tamano_pagina,
            desplazamiento=self.pagina_detalle * tamano_pagina,
        )
        self._actualizar_paginacion_detalle()
        if not ampollas:
            self._vacio(self.lista_detalle, "No hay ampollas con stock para este filtro.")
            return

        columnas_detalle = [
            ("Vacuna", 1),
            ("N° lote", 1),
            ("Vencimiento", 1),
            ("Dosis restantes", 1),
            ("Estado", 1),
        ]
        if id_vacunatorio is None:
            columnas_detalle.append(("Vacunatorio", 1))

        self._encabezado(self.lista_detalle, columnas_detalle)
        hoy = date.today().isoformat()
        for i, ampolla in enumerate(ampollas):
            vencida = ampolla["fecha_vencimiento"] < hoy
            estado = "Vencida" if vencida else ("Abierta" if ampolla["fecha_apertura"] else "Cerrada")

            valores = [
                ampolla["nombre_vacuna"],
                ampolla["numero_lote"],
                ampolla["fecha_vencimiento"],
                ampolla["dosis_disponibles"],
                estado,
            ]
            if id_vacunatorio is None:
                valores.append(ampolla["nombre_vacunatorio"])

            self._fila(
                self.lista_detalle,
                valores,
                alterna=i % 2 == 1,
                color_texto=tema.ERROR if vencida else None,
            )


class VentanaAjusteStock(ctk.CTkToplevel):
    def __init__(self, master, usuario_logueado, al_guardar):
        super().__init__(master)
        self.usuario_logueado = usuario_logueado
        self.al_guardar = al_guardar
        self.vacunatorios = list(listar_vacunatorios())
        self.vacunas = list(listar_vacunas())
        self.lotes = list(listar_lotes())
        self.mapa_vacunatorios = {
            vacunatorio["nombre"]: vacunatorio["id_vacunatorio"]
            for vacunatorio in self.vacunatorios
        }
        self.mapa_vacunas = {
            vacuna["nombre"]: vacuna["id_vacuna"] for vacuna in self.vacunas
        }
        self.lotes_por_opcion = {}

        self.title("Ajustar stock manualmente")
        self.geometry("500x490")
        self.resizable(False, False)
        self._construir_formulario()

    def _construir_formulario(self):
        marco = ctk.CTkFrame(self, fg_color="transparent")
        marco.pack(fill="both", expand=True, padx=24, pady=20)

        ctk.CTkLabel(
            marco,
            text="Ajuste manual de dosis",
            font=ctk.CTkFont(size=18, weight="bold"),
        ).pack(anchor="w", pady=(0, 12))

        ctk.CTkLabel(marco, text="Vacunatorio").pack(anchor="w")
        opciones_vacunatorios = list(self.mapa_vacunatorios)
        self.combo_vacunatorio = ctk.CTkComboBox(
            marco, values=opciones_vacunatorios, state="readonly"
        )
        self.combo_vacunatorio.pack(fill="x", pady=(2, 10))
        nombre_vacunatorio = next(
            (
                v["nombre"]
                for v in self.vacunatorios
                if self.usuario_logueado
                and v["id_vacunatorio"] == self.usuario_logueado["id_vacunatorio"]
            ),
            opciones_vacunatorios[0] if opciones_vacunatorios else "",
        )
        self.combo_vacunatorio.set(nombre_vacunatorio)

        ctk.CTkLabel(marco, text="Vacuna").pack(anchor="w")
        self.combo_vacuna = ctk.CTkComboBox(
            marco,
            values=list(self.mapa_vacunas),
            state="readonly",
            command=self._actualizar_lotes,
        )
        self.combo_vacuna.pack(fill="x", pady=(2, 10))
        self.combo_vacuna.set(self.vacunas[0]["nombre"] if self.vacunas else "")

        ctk.CTkLabel(marco, text="Lote").pack(anchor="w")
        self.combo_lote = ctk.CTkComboBox(
            marco, values=[], state="readonly", width=420
        )
        self.combo_lote.pack(fill="x", pady=(2, 10))
        self._actualizar_lotes(self.combo_vacuna.get())

        ctk.CTkLabel(marco, text="Operación").pack(anchor="w")
        self.combo_operacion = ctk.CTkOptionMenu(
            marco, values=["Agregar dosis", "Quitar dosis"]
        )
        self.combo_operacion.pack(fill="x", pady=(2, 10))
        self.combo_operacion.set("Agregar dosis")

        ctk.CTkLabel(marco, text="Cantidad de dosis").pack(anchor="w")
        self.entrada_dosis = ctk.CTkEntry(
            marco, placeholder_text="Ingresá una cantidad entera mayor que cero"
        )
        self.entrada_dosis.pack(fill="x", pady=(2, 10))

        ctk.CTkLabel(marco, text="Motivo obligatorio").pack(anchor="w")
        self.entrada_motivo = ctk.CTkEntry(
            marco, placeholder_text="Por ejemplo: corrección de inventario"
        )
        self.entrada_motivo.pack(fill="x", pady=(2, 14))

        ctk.CTkLabel(
            marco,
            text=(
                "Los ajustes quedan registrados con el usuario y el motivo. "
                "Las dosis agregadas se distribuyen en ampollas del lote."
            ),
            justify="left",
            wraplength=440,
        ).pack(anchor="w", pady=(0, 12))

        tema.Boton(
            marco, text="Guardar ajuste", command=self._guardar
        ).pack(fill="x")

    def _actualizar_lotes(self, nombre_vacuna):
        id_vacuna = self.mapa_vacunas.get(nombre_vacuna)
        self.lotes_por_opcion = {
            f"{lote['numero_lote']} · vence {lote['fecha_vencimiento']} · ID {lote['id_lote']}":
                lote["id_lote"]
            for lote in self.lotes
            if lote["id_vacuna"] == id_vacuna
        }
        opciones = list(self.lotes_por_opcion)
        self.combo_lote.configure(values=opciones)
        self.combo_lote.set(opciones[0] if opciones else "")

    def _guardar(self):
        try:
            id_vacunatorio = self.mapa_vacunatorios[self.combo_vacunatorio.get()]
            id_lote = self.lotes_por_opcion[self.combo_lote.get()]
            id_usuario = int(self.usuario_logueado["id_usuario"])
            cantidad = int(self.entrada_dosis.get().strip())
            if cantidad <= 0:
                raise ValueError("La cantidad debe ser mayor que cero.")
            delta = cantidad if self.combo_operacion.get() == "Agregar dosis" else -cantidad
            if not self.entrada_motivo.get().strip():
                raise ValueError("Ingresá el motivo del ajuste.")

            if not messagebox.askyesno(
                "Confirmar ajuste",
                f"¿Confirmás el ajuste de {delta:+d} dosis?",
                parent=self,
            ):
                return

            total = ajustar_stock_manual(
                id_vacunatorio=id_vacunatorio,
                id_lote=id_lote,
                dosis_delta=delta,
                id_usuario=id_usuario,
                motivo=self.entrada_motivo.get(),
            )
        except (KeyError, TypeError, ValueError, sqlite3.Error) as error:
            messagebox.showerror("No se pudo ajustar el stock", str(error), parent=self)
            return

        self.al_guardar()
        messagebox.showinfo(
            "Ajuste guardado",
            f"El ajuste fue registrado. El lote queda con {total} dosis "
            "en el vacunatorio seleccionado.",
            parent=self,
        )
        self.destroy()