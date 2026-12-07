import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from modelos.stock import ajustar_stock_manual


def conectar_a(ruta):
    conexion = sqlite3.connect(ruta)
    conexion.row_factory = sqlite3.Row
    conexion.execute("PRAGMA foreign_keys = ON")
    return conexion


class PruebasAjusteStock(unittest.TestCase):
    def setUp(self):
        self.directorio = tempfile.TemporaryDirectory()
        self.base = Path(self.directorio.name) / "base.sqlite3"
        ruta_sql = (
            Path(__file__).resolve().parents[1]
            / "database"
            / "sistema_vacunacion.sql"
        )
        conexion = sqlite3.connect(self.base)
        conexion.executescript(ruta_sql.read_text(encoding="utf-8"))
        conexion.execute(
            "INSERT INTO VACUNATORIO (nombre, direccion) VALUES (?, ?)",
            ("Central", "Dirección"),
        )
        conexion.execute(
            """
            INSERT INTO USUARIO (nombre, apellido, usuario, contrasena, id_vacunatorio)
            VALUES ('Ana', 'Prueba', 'ana', 'hash', 1)
            """
        )
        conexion.execute(
            "INSERT INTO VACUNA (nombre, dosis_por_ampolla) VALUES (?, ?)",
            ("Vacuna de prueba", 5),
        )
        self.id_lote = conexion.execute(
            """
            INSERT INTO LOTE (
                numero_lote, fecha_vencimiento, cantidad_ampollas,
                id_vacuna, id_vacunatorio
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (
                "L-1",
                (date.today() + timedelta(days=30)).isoformat(),
                1,
                1,
                1,
            ),
        ).lastrowid
        conexion.execute(
            """
            INSERT INTO AMPOLLA (dosis_disponibles, id_lote, id_vacunatorio_actual)
            VALUES (4, ?, 1)
            """,
            (self.id_lote,),
        )
        conexion.commit()
        conexion.close()
        self.parche = patch(
            "modelos.stock.obtener_conexion",
            side_effect=lambda: conectar_a(self.base),
        )
        self.parche.start()
        self.addCleanup(self.parche.stop)
        self.addCleanup(self.directorio.cleanup)

    def test_agrega_dosis_en_ampollas_y_actualiza_cantidad_del_lote(self):
        total = ajustar_stock_manual(1, self.id_lote, 7, 1, "Corrección de inventario")

        conexion = sqlite3.connect(self.base)
        try:
            ampollas = conexion.execute(
                """
                SELECT dosis_disponibles, fecha_apertura
                FROM AMPOLLA WHERE id_lote = ? ORDER BY id_ampolla
                """,
                (self.id_lote,),
            ).fetchall()
            cantidad_lote = conexion.execute(
                "SELECT cantidad_ampollas FROM LOTE WHERE id_lote = ?",
                (self.id_lote,),
            ).fetchone()[0]
            ajuste = conexion.execute(
                """
                SELECT dosis_ajustadas, dosis_antes, dosis_despues, motivo
                FROM AJUSTE_STOCK
                """
            ).fetchone()
        finally:
            conexion.close()

        self.assertEqual(total, 11)
        self.assertEqual([fila[0] for fila in ampollas], [4, 5, 2])
        self.assertIsNotNone(ampollas[2][1])
        self.assertEqual(cantidad_lote, 3)
        self.assertEqual(ajuste, (7, 4, 11, "Corrección de inventario"))

    def test_quita_dosis_sin_dejar_stock_negativo(self):
        ajustar_stock_manual(1, self.id_lote, -3, 1, "Conteo físico")

        conexion = sqlite3.connect(self.base)
        try:
            dosis = conexion.execute(
                "SELECT dosis_disponibles FROM AMPOLLA WHERE id_lote = ?",
                (self.id_lote,),
            ).fetchone()[0]
        finally:
            conexion.close()
        self.assertEqual(dosis, 1)

    def test_rechaza_retiro_superior_al_stock_sin_registrar_ajuste(self):
        with self.assertRaisesRegex(ValueError, "No hay suficientes dosis"):
            ajustar_stock_manual(1, self.id_lote, -5, 1, "Conteo físico")

        conexion = sqlite3.connect(self.base)
        try:
            cantidad_ajustes = conexion.execute(
                "SELECT COUNT(*) FROM AJUSTE_STOCK"
            ).fetchone()[0]
            dosis = conexion.execute(
                "SELECT dosis_disponibles FROM AMPOLLA WHERE id_lote = ?",
                (self.id_lote,),
            ).fetchone()[0]
        finally:
            conexion.close()
        self.assertEqual(cantidad_ajustes, 0)
        self.assertEqual(dosis, 4)

    def test_no_agrega_stock_a_un_lote_vencido(self):
        conexion = sqlite3.connect(self.base)
        conexion.execute(
            "UPDATE LOTE SET fecha_vencimiento = ? WHERE id_lote = ?",
            ((date.today() - timedelta(days=1)).isoformat(), self.id_lote),
        )
        conexion.commit()
        conexion.close()

        with self.assertRaisesRegex(ValueError, "lote vencido"):
            ajustar_stock_manual(1, self.id_lote, 1, 1, "Corrección")

    def test_rechaza_capacidad_cero_sin_quedar_en_bucle(self):
        conexion = sqlite3.connect(self.base)
        conexion.execute("UPDATE VACUNA SET dosis_por_ampolla = 0")
        conexion.commit()
        conexion.close()

        with self.assertRaisesRegex(ValueError, "capacidad.*mayor que cero"):
            ajustar_stock_manual(1, self.id_lote, 1, 1, "Corrección")

        conexion = sqlite3.connect(self.base)
        try:
            cantidad_ampollas = conexion.execute(
                "SELECT COUNT(*) FROM AMPOLLA WHERE id_lote = ?",
                (self.id_lote,),
            ).fetchone()[0]
            cantidad_ajustes = conexion.execute(
                "SELECT COUNT(*) FROM AJUSTE_STOCK"
            ).fetchone()[0]
        finally:
            conexion.close()
        self.assertEqual(cantidad_ampollas, 1)
        self.assertEqual(cantidad_ajustes, 0)


if __name__ == "__main__":
    unittest.main()
