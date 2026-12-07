import tempfile
import unittest
from pathlib import Path

from vistas.remito_pdf import (
    generar_pdf_remito,
    guardar_pdf_generado,
    separar_fecha_hora,
)


class PruebasRemitoPDF(unittest.TestCase):
    def test_separa_fecha_y_hora(self):
        self.assertEqual(
            separar_fecha_hora("2026-11-20 10:30:45"),
            ("20/11/2026", "10:30:45"),
        )
        self.assertEqual(
            separar_fecha_hora("2026-11-20"),
            ("20/11/2026", "-"),
        )

    def test_genera_pdf_con_original_y_duplicado(self):
        datos = {
            "numero": "R-123",
            "fecha": "2026-11-20 10:30:00",
            "origen": "Central",
            "destino": "Sucursal",
            "emisor": "Ana Prueba",
            "observaciones": "Traslado de prueba",
        }
        detalles = [
            {
                "vacuna_nombre": "Vacuna de prueba",
                "numero_lote": "L-1",
                "fecha_vencimiento": "2027-01-01",
                "cantidad": 2,
            }
        ]

        with tempfile.TemporaryDirectory() as directorio:
            ruta = Path(directorio) / "remito.pdf"

            resultado = generar_pdf_remito(ruta, datos, detalles)

            self.assertEqual(resultado, ruta)
            self.assertTrue(ruta.is_file())
            self.assertTrue(ruta.read_bytes().startswith(b"%PDF-"))

    def test_permite_generar_el_remito_mas_de_una_vez(self):
        datos = {
            "numero": "R-123",
            "fecha": "2026-11-20 10:30:00",
            "origen": "Central",
            "destino": "Sucursal",
            "emisor": "Ana Prueba",
            "observaciones": "Traslado de prueba",
        }

        with tempfile.TemporaryDirectory() as directorio:
            ruta = Path(directorio) / "remito.pdf"
            for _ in range(2):
                generar_pdf_remito(ruta, datos, [])
                self.assertTrue(ruta.is_file())

    def test_guarda_pdf_generado_en_una_carpeta_permanente(self):
        with tempfile.TemporaryDirectory() as directorio:
            temporal = Path(directorio) / "temporal.pdf"
            destino = Path(directorio) / "remitos" / "remito_1.pdf"
            temporal.write_bytes(b"%PDF-prueba")

            resultado = guardar_pdf_generado(temporal, destino)

            self.assertEqual(resultado, destino)
            self.assertEqual(destino.read_bytes(), b"%PDF-prueba")


if __name__ == "__main__":
    unittest.main()
