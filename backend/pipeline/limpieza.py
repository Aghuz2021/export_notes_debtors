"""Módulo de limpieza inicial de datos."""

import pandas as pd


def normalizar_encabezados(df: pd.DataFrame) -> pd.DataFrame:
    """Elimina saltos de línea y espacios extra en los nombres de las columnas."""
    df_copia = df.copy()
    df_copia.columns = (
        df_copia.columns
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )
    return df_copia


def limpiar_columnas(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normaliza los encabezados y elimina las columnas innecesarias,
    retornando una copia independiente y limpia del DataFrame.
    """
    df_limpio = normalizar_encabezados(df)

    columnas_a_eliminar = [
        "fecha de carga",
        "Unnamed: 1",
        "Mora",
        "Teléfono 1",
        "Teléfono 2",
        "Correo",
        "Cantidad de meses que debe (se auto completa)",
        "Fecha ultimo pago",
        "Fecha de la primer cuota en mora (Creado por agus)",
        "Dias de mora (Crado por agus)",
        "Meses en mora",
        "Proximos a vencer/vencidos (",
        "Notificacion",
        "Fecha notificacion",
        "Notificación",
        "Comentario",
        "LINK / FECHA DE LA ULTIMA NOTIF",
    ]

    return df_limpio.drop(columns=columnas_a_eliminar, errors="ignore").copy()