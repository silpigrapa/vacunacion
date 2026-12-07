"""Generación de remitos de transferencia en PDF."""

import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def separar_fecha_hora(fecha):
    """Separa el valor almacenado como fecha y hora para mostrarlo en el remito."""
    texto = str(fecha).strip()
    try:
        fecha_hora = datetime.fromisoformat(texto)
    except ValueError:
        fecha_texto, separador, hora_texto = texto.partition(" ")
        return fecha_texto, hora_texto if separador else "-"

    fecha_formateada = fecha_hora.strftime("%d/%m/%Y")
    hora_formateada = fecha_hora.strftime("%H:%M:%S") if "T" in texto or " " in texto else "-"
    return fecha_formateada, hora_formateada


def guardar_pdf_generado(ruta_origen, ruta_destino):
    """Copia un PDF a su ubicación permanente mediante un reemplazo atómico."""
    origen = Path(ruta_origen)
    destino = Path(ruta_destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    descriptor, nombre_temporal = tempfile.mkstemp(
        prefix=f".{destino.stem}_",
        suffix=".pdf",
        dir=destino.parent,
    )
    os.close(descriptor)

    try:
        shutil.copyfile(origen, nombre_temporal)
        os.replace(nombre_temporal, destino)
    finally:
        if os.path.exists(nombre_temporal):
            os.unlink(nombre_temporal)

    return destino


def generar_pdf_remito(ruta, datos, detalles):
    """Guarda un PDF con dos páginas: Original y Duplicado."""
    destino = Path(ruta)
    descriptor, nombre_temporal = tempfile.mkstemp(
        prefix=f".{destino.stem}_",
        suffix=".pdf",
        dir=destino.parent,
    )
    os.close(descriptor)

    estilos = getSampleStyleSheet()
    estilo_titulo = ParagraphStyle(
        "RemitoTitulo",
        parent=estilos["Title"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=18,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#174c3c"),
        spaceAfter=8 * mm,
    )
    estilo_ejemplar = ParagraphStyle(
        "RemitoEjemplar",
        parent=estilos["Heading2"],
        alignment=TA_CENTER,
        spaceAfter=8 * mm,
    )
    estilo_campo = ParagraphStyle(
        "RemitoCampo",
        parent=estilos["BodyText"],
        fontSize=10,
        leading=14,
    )
    estilo_celda = ParagraphStyle(
        "RemitoCelda",
        parent=estilos["BodyText"],
        fontSize=8,
        leading=10,
    )

    story = []
    fecha, hora = separar_fecha_hora(datos["fecha"])
    for indice, ejemplar in enumerate(("ORIGINAL", "DUPLICADO")):
        story.extend(
            [
                Paragraph("REMITO DE TRANSFERENCIA", estilo_titulo),
                Paragraph(escape(ejemplar), estilo_ejemplar),
                Paragraph(
                    f"<b>Número:</b> {escape(str(datos['numero']))}",
                    estilo_campo,
                ),
                Paragraph(
                    f"<b>Fecha:</b> {escape(fecha)}",
                    estilo_campo,
                ),
                Paragraph(
                    f"<b>Hora:</b> {escape(hora)}",
                    estilo_campo,
                ),
                Paragraph(
                    f"<b>Origen:</b> {escape(str(datos['origen']))}",
                    estilo_campo,
                ),
                Paragraph(
                    f"<b>Destino:</b> {escape(str(datos['destino']))}",
                    estilo_campo,
                ),
                Paragraph(
                    f"<b>Emitido por:</b> {escape(str(datos['emisor']))}",
                    estilo_campo,
                ),
                Spacer(1, 5 * mm),
            ]
        )

        filas = [
            [
                Paragraph("<b>Vacuna</b>", estilo_celda),
                Paragraph("<b>N° lote</b>", estilo_celda),
                Paragraph("<b>Vencimiento</b>", estilo_celda),
                Paragraph("<b>Ampollas</b>", estilo_celda),
            ]
        ]
        filas.extend(
            [
                Paragraph(escape(str(detalle["vacuna_nombre"])), estilo_celda),
                Paragraph(escape(str(detalle["numero_lote"])), estilo_celda),
                Paragraph(escape(str(detalle["fecha_vencimiento"])), estilo_celda),
                Paragraph(str(int(detalle["cantidad"])), estilo_celda),
            ]
            for detalle in detalles
        )
        tabla = Table(
            filas,
            colWidths=(58 * mm, 38 * mm, 42 * mm, 34 * mm),
            repeatRows=1,
        )
        tabla.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e4eee9")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#66736d")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("ALIGN", (-1, 0), (-1, -1), "CENTER"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.extend(
            [
                tabla,
                Spacer(1, 6 * mm),
                Paragraph(
                    f"<b>Observaciones:</b> "
                    f"{escape(str(datos['observaciones']))}",
                    estilo_campo,
                ),
                Spacer(1, 35 * mm),
            ]
        )
        firmas = Table(
            [[
                Paragraph(
                    "Firma y aclaración<br/>Responsable del vacunatorio de origen",
                    estilo_celda,
                ),
                Paragraph(
                    "Firma y aclaración<br/>Responsable del vacunatorio de destino",
                    estilo_celda,
                ),
            ]],
            colWidths=(86 * mm, 86 * mm),
        )
        firmas.setStyle(
            TableStyle(
                [
                    ("LINEABOVE", (0, 0), (-1, -1), 0.6, colors.black),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(firmas)
        if indice == 0:
            story.append(PageBreak())

    try:
        documento = SimpleDocTemplate(
            nombre_temporal,
            pagesize=A4,
            leftMargin=16 * mm,
            rightMargin=16 * mm,
            topMargin=16 * mm,
            bottomMargin=16 * mm,
            title=f"Remito {datos['numero']}",
        )
        documento.build(story)
        os.replace(nombre_temporal, destino)
    finally:
        if os.path.exists(nombre_temporal):
            os.unlink(nombre_temporal)

    return destino
