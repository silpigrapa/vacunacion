"""
Modelo de STOCK / AMPOLLAS.
Permite consultar las ampollas registradas en un vacunatorio,
registrar la apertura de ampollas, descontar dosis aplicadas y ver resúmenes.
"""

from database.conexion import obtener_conexion
from datetime import datetime


def ajustar_stock_manual(
    id_vacunatorio: int,
    id_lote: int,
    dosis_delta: int,
    id_usuario: int,
    motivo: str,
):
    """Ajusta dosis de un lote en un vacunatorio y registra quién y por qué."""
    id_vacunatorio = int(id_vacunatorio)
    id_lote = int(id_lote)
    id_usuario = int(id_usuario)
    dosis_delta = int(dosis_delta)
    motivo = motivo.strip()

    if dosis_delta == 0:
        raise ValueError("El ajuste debe ser distinto de cero.")
    if not motivo:
        raise ValueError("Ingresá el motivo del ajuste.")

    conexion = obtener_conexion()
    cursor = conexion.cursor()
    try:
        cursor.execute(
            """
            SELECT l.fecha_vencimiento, l.cantidad_ampollas,
                   v.dosis_por_ampolla
            FROM LOTE l
            JOIN VACUNA v ON v.id_vacuna = l.id_vacuna
            WHERE l.id_lote = ?
            """,
            (id_lote,),
        )
        lote = cursor.fetchone()
        if lote is None:
            raise ValueError("El lote seleccionado no existe.")

        cursor.execute(
            """
            SELECT COALESCE(SUM(dosis_disponibles), 0) AS dosis
            FROM AMPOLLA
            WHERE id_lote = ? AND id_vacunatorio_actual = ?
            """,
            (id_lote, id_vacunatorio),
        )
        dosis_antes = cursor.fetchone()["dosis"]
        dosis_despues = dosis_antes + dosis_delta
        fecha_actual = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if dosis_delta > 0:
            if lote["fecha_vencimiento"] < datetime.now().date().isoformat():
                raise ValueError("No se puede agregar stock a un lote vencido.")

            capacidad = int(lote["dosis_por_ampolla"])
            if capacidad <= 0:
                raise ValueError(
                    "La capacidad de dosis por ampolla debe ser mayor que cero."
                )
            ampollas_nuevas = 0
            dosis_restantes = dosis_delta
            while dosis_restantes:
                dosis_ampolla = min(capacidad, dosis_restantes)
                fecha_apertura = fecha_actual if dosis_ampolla < capacidad else None
                cursor.execute(
                    """
                    INSERT INTO AMPOLLA (
                        fecha_apertura, dosis_disponibles, id_lote,
                        id_vacunatorio_actual
                    ) VALUES (?, ?, ?, ?)
                    """,
                    (
                        fecha_apertura,
                        dosis_ampolla,
                        id_lote,
                        id_vacunatorio,
                    ),
                )
                ampollas_nuevas += 1
                dosis_restantes -= dosis_ampolla

            cursor.execute(
                """
                UPDATE LOTE
                SET cantidad_ampollas = cantidad_ampollas + ?
                WHERE id_lote = ?
                """,
                (ampollas_nuevas, id_lote),
            )
        else:
            dosis_a_quitar = abs(dosis_delta)
            if dosis_antes < dosis_a_quitar:
                raise ValueError(
                    f"No hay suficientes dosis para quitar. Disponibles: {dosis_antes}."
                )

            cursor.execute(
                """
                SELECT id_ampolla, dosis_disponibles, fecha_apertura
                FROM AMPOLLA
                WHERE id_lote = ?
                  AND id_vacunatorio_actual = ?
                  AND dosis_disponibles > 0
                ORDER BY id_ampolla
                """,
                (id_lote, id_vacunatorio),
            )
            ampollas = cursor.fetchall()
            for ampolla in ampollas:
                if dosis_a_quitar == 0:
                    break
                a_quitar = min(dosis_a_quitar, ampolla["dosis_disponibles"])
                nuevas_dosis = ampolla["dosis_disponibles"] - a_quitar
                fecha_apertura = ampolla["fecha_apertura"]
                if nuevas_dosis and fecha_apertura is None:
                    fecha_apertura = fecha_actual
                cursor.execute(
                    """
                    UPDATE AMPOLLA
                    SET dosis_disponibles = ?, fecha_apertura = ?
                    WHERE id_ampolla = ?
                    """,
                    (nuevas_dosis, fecha_apertura, ampolla["id_ampolla"]),
                )
                dosis_a_quitar -= a_quitar

        cursor.execute(
            """
            INSERT INTO AJUSTE_STOCK (
                fecha, id_vacunatorio, id_lote, id_usuario,
                dosis_ajustadas, dosis_antes, dosis_despues, motivo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fecha_actual,
                id_vacunatorio,
                id_lote,
                id_usuario,
                dosis_delta,
                dosis_antes,
                dosis_despues,
                motivo,
            ),
        )
        conexion.commit()
        return dosis_despues
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()


def obtener_stock_por_vacunatorio(id_vacunatorio: int = None):
    """
    Devuelve el inventario detallado de ampollas.
    Si se especifica id_vacunatorio, filtra por ese centro de salud.
    """
    conexion = obtener_conexion()
    cursor = conexion.cursor()

    sql = """
        SELECT 
            a.id_ampolla,
            v.nombre AS vacuna,
            v.nombre AS vacuna_nombre,
            l.numero_lote,
            l.fecha_vencimiento,
            a.dosis_disponibles,
            v.dosis_por_ampolla,
            a.fecha_apertura,
            vc.nombre AS vacunatorio
        FROM AMPOLLA a
        INNER JOIN LOTE l ON a.id_lote = l.id_lote
        INNER JOIN VACUNA v ON l.id_vacuna = v.id_vacuna
        INNER JOIN VACUNATORIO vc ON a.id_vacunatorio_actual = vc.id_vacunatorio
        WHERE a.dosis_disponibles > 0
          AND l.fecha_vencimiento >= date('now', 'localtime')
    """

    parametros = []
    if id_vacunatorio is not None:
        sql += " AND a.id_vacunatorio_actual = ?"
        parametros.append(id_vacunatorio)

    sql += " ORDER BY l.fecha_vencimiento ASC, a.id_ampolla ASC"

    cursor.execute(sql, parametros)
    filas = cursor.fetchall()
    conexion.close()
    return filas


def obtener_resumen_stock(id_vacunatorio: int = None):
    """
    Devuelve stock vigente y, por separado, las dosis vencidas.
    """
    conexion = obtener_conexion()
    try:
        cursor = conexion.cursor()
        sql = """
            SELECT
                COUNT(DISTINCT CASE
                    WHEN l.fecha_vencimiento >= date('now', 'localtime')
                    THEN l.id_vacuna
                END) AS vacunas_con_stock,
                COUNT(CASE
                    WHEN l.fecha_vencimiento >= date('now', 'localtime')
                    THEN a.id_ampolla
                END) AS ampollas_con_stock,
                COALESCE(SUM(CASE
                    WHEN l.fecha_vencimiento >= date('now', 'localtime')
                    THEN a.dosis_disponibles
                END), 0) AS dosis_disponibles,
                COALESCE(SUM(CASE
                    WHEN l.fecha_vencimiento < date('now', 'localtime')
                    THEN a.dosis_disponibles
                END), 0) AS dosis_vencidas
            FROM AMPOLLA a
            INNER JOIN LOTE l ON a.id_lote = l.id_lote
            WHERE a.dosis_disponibles > 0
        """
        parametros = []
        if id_vacunatorio is not None:
            sql += " AND a.id_vacunatorio_actual = ?"
            parametros.append(id_vacunatorio)

        cursor.execute(sql, parametros)
        return cursor.fetchone()
    finally:
        conexion.close()


def descontar_dosis_ampolla(id_ampolla: int, dosis_a_descontar: int = 1):
    """
    Descuenta una o más dosis de una ampolla específica.
    Si la ampolla no estaba abierta, registra automáticamente la fecha de apertura.
    """
    conexion = obtener_conexion()
    cursor = conexion.cursor()

    cursor.execute(
        "SELECT dosis_disponibles, fecha_apertura FROM AMPOLLA WHERE id_ampolla = ?",
        (id_ampolla,)
    )
    ampolla = cursor.fetchone()

    if not ampolla:
        conexion.close()
        raise ValueError("La ampolla especificada no existe.")

    dosis_actuales = ampolla["dosis_disponibles"]

    if dosis_actuales < dosis_a_descontar:
        conexion.close()
        raise ValueError(f"No hay suficientes dosis. Disponibles: {dosis_actuales}")

    nuevas_dosis = dosis_actuales - dosis_a_descontar
    fecha_actual = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if ampolla["fecha_apertura"] is None:
        cursor.execute(
            """
            UPDATE AMPOLLA
            SET dosis_disponibles = ?, fecha_apertura = ?
            WHERE id_ampolla = ?
            """,
            (nuevas_dosis, fecha_actual, id_ampolla)
        )
    else:
        cursor.execute(
            """
            UPDATE AMPOLLA
            SET dosis_disponibles = ?
            WHERE id_ampolla = ?
            """,
            (nuevas_dosis, id_ampolla)
        )

    conexion.commit()
    conexion.close()
    return nuevas_dosis


# --- ALIAS DE COMPATIBILIDAD ---
def contar_ampollas_detalle(id_vacunatorio: int = None):
    conexion = obtener_conexion()
    try:
        cursor = conexion.cursor()
        sql = "SELECT COUNT(*) FROM AMPOLLA WHERE dosis_disponibles > 0"
        parametros = []
        if id_vacunatorio is not None:
            sql += " AND id_vacunatorio_actual = ?"
            parametros.append(id_vacunatorio)

        cursor.execute(sql, parametros)
        return cursor.fetchone()[0]
    finally:
        conexion.close()


def listar_ampollas_detalle(
    id_vacunatorio: int = None,
    limite: int = None,
    desplazamiento: int = 0,
):
    conexion = obtener_conexion()
    try:
        cursor = conexion.cursor()
        sql = """
            SELECT
                a.id_ampolla,
                v.nombre AS nombre_vacuna,
                l.numero_lote,
                l.fecha_vencimiento,
                a.dosis_disponibles,
                a.fecha_apertura,
                vc.nombre AS nombre_vacunatorio
            FROM AMPOLLA a
            INNER JOIN LOTE l ON a.id_lote = l.id_lote
            INNER JOIN VACUNA v ON l.id_vacuna = v.id_vacuna
            INNER JOIN VACUNATORIO vc ON a.id_vacunatorio_actual = vc.id_vacunatorio
            WHERE a.dosis_disponibles > 0
        """
        parametros = []
        if id_vacunatorio is not None:
            sql += " AND a.id_vacunatorio_actual = ?"
            parametros.append(id_vacunatorio)

        sql += " ORDER BY l.fecha_vencimiento ASC, a.id_ampolla ASC"
        if limite is not None:
            if limite <= 0 or desplazamiento < 0:
                raise ValueError("El límite debe ser positivo y el desplazamiento no negativo.")
            sql += " LIMIT ? OFFSET ?"
            parametros.extend((limite, desplazamiento))
        cursor.execute(sql, parametros)
        return cursor.fetchall()
    finally:
        conexion.close()

def listar_stock_por_vacunatorio(id_vacunatorio: int = None):
    conexion = obtener_conexion()
    try:
        cursor = conexion.cursor()
        sql = """
            SELECT
                v.id_vacuna,
                v.nombre AS nombre_vacuna,
                v.fabricante,
                COUNT(CASE
                    WHEN l.fecha_vencimiento >= date('now', 'localtime')
                    THEN a.id_ampolla
                END) AS cantidad_ampollas,
                COALESCE(SUM(CASE
                    WHEN l.fecha_vencimiento >= date('now', 'localtime')
                    THEN a.dosis_disponibles
                END), 0) AS dosis_disponibles,
                COALESCE(SUM(CASE
                    WHEN l.fecha_vencimiento < date('now', 'localtime')
                    THEN a.dosis_disponibles
                END), 0) AS dosis_vencidas,
                COALESCE(
                    MIN(CASE
                        WHEN l.fecha_vencimiento >= date('now', 'localtime')
                        THEN l.fecha_vencimiento
                    END),
                    MIN(l.fecha_vencimiento)
                ) AS proximo_vencimiento
            FROM AMPOLLA a
            INNER JOIN LOTE l ON a.id_lote = l.id_lote
            INNER JOIN VACUNA v ON l.id_vacuna = v.id_vacuna
            WHERE a.dosis_disponibles > 0
        """
        parametros = []
        if id_vacunatorio is not None:
            sql += " AND a.id_vacunatorio_actual = ?"
            parametros.append(id_vacunatorio)

        sql += " GROUP BY v.id_vacuna, v.nombre, v.fabricante ORDER BY v.nombre"
        cursor.execute(sql, parametros)
        return cursor.fetchall()
    finally:
        conexion.close()

def registrar_descuento_dosis(id_ampolla: int, dosis: int = 1):
    return descontar_dosis_ampolla(id_ampolla, dosis)