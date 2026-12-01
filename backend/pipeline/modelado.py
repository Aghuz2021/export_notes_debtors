"""Módulo de modelado de negocio y exportación a la capa Gold."""

import json
import os
import pandas as pd

try:
    # Cuando ejecutas desde la raíz: uvicorn backend.main:app --reload
    from backend.pipeline.limpieza import limpiar_columnas
except ImportError:
    # Cuando ejecutas desde adentro de backend/: uvicorn main:app --reload
    from pipeline.limpieza import limpiar_columnas


def formatear_cuenta_y_tipos(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convierte N° de Cuenta, Digito Verificador y Fecha de firma convenio a str,
    y crea la columna 'Cuenta Completa' uniendo cuenta y dígito verificador con '/'.
    """
    df_mod = df.copy()

    columnas_str = [
        "N° de Cuenta",
        "Digito Verificador",
        "Fecha de firma convenio",
    ]

    for col in columnas_str:
        if col in df_mod.columns:
            df_mod[col] = (
                df_mod[col]
                .fillna("")
                .astype(str)
                .str.replace(r"\.0$", "", regex=True)
                .str.strip()
            )

    if "N° de Cuenta" in df_mod.columns and "Digito Verificador" in df_mod.columns:
        cuenta_unida = (
            df_mod["N° de Cuenta"] + "/" + df_mod["Digito Verificador"]
        ).replace("/", "")
        pos = df_mod.columns.get_loc("Digito Verificador") + 1
        df_mod.insert(pos, "Cuenta Completa", cuenta_unida)

    return df_mod


def separar_codigo_manzana_casa(df: pd.DataFrame) -> pd.DataFrame:
    """
    Separa la columna 'Codigo' usando el punto ('.'):
    - Lo que está antes del punto -> 'Manzana'
    - Lo que está después del punto -> 'Casa'
    """
    df_mod = df.copy()

    if "Codigo" in df_mod.columns:
        codigos = df_mod["Codigo"].fillna("").astype(str).str.strip()
        partes = codigos.str.split(".", n=1, expand=True)

        manzana = partes[0].str.strip()
        casa = partes[1].fillna("").str.strip() if 1 in partes.columns else ""

        pos = df_mod.columns.get_loc("Codigo") + 1
        df_mod.insert(pos, "Manzana", manzana)
        df_mod.insert(pos + 1, "Casa", casa)

    return df_mod


def modelar_datos(df_crudo: pd.DataFrame) -> pd.DataFrame:
    """
    Pipeline completo:
    1. Trae el DataFrame limpio desde limpieza.py
    2. Formatea tipos y crea 'Cuenta Completa'
    3. Separa 'Codigo' en 'Manzana' y 'Casa'
    """
    df_limpio = limpiar_columnas(df_crudo)
    df_modelado = formatear_cuenta_y_tipos(df_limpio)
    df_modelado = separar_codigo_manzana_casa(df_modelado)
    return df_modelado


def exportar_a_gold(
    df_modelado: pd.DataFrame,
    nombre_base: str = "deudores_gold",
    carpeta_gold: str | None = None,
) -> dict[str, str]:
    """
    Exporta el DataFrame modelado en CSV y JSON directamente dentro de
    la carpeta existente backend/data/gold/, sin escapar las barras '/'.
    """
    if carpeta_gold is None:
        ruta_pipeline = os.path.abspath(os.path.dirname(__file__))
        ruta_backend = os.path.abspath(os.path.join(ruta_pipeline, ".."))
        carpeta_gold = os.path.join(ruta_backend, "data", "gold")

    if not os.path.isdir(carpeta_gold):
        raise FileNotFoundError(f"La carpeta destino no existe: {carpeta_gold}")

    nombre_sin_ext = os.path.splitext(nombre_base)[0]

    ruta_csv = os.path.join(carpeta_gold, f"{nombre_sin_ext}.csv")
    ruta_json = os.path.join(carpeta_gold, f"{nombre_sin_ext}.json")

    df_modelado.to_csv(ruta_csv, index=False, encoding="utf-8-sig")

    registros = df_modelado.fillna("").to_dict(orient="records")
    with open(ruta_json, "w", encoding="utf-8") as archivo_json:
        json.dump(registros, archivo_json, ensure_ascii=False, indent=2)

    return {
        "csv": ruta_csv,
        "json": ruta_json,
    }