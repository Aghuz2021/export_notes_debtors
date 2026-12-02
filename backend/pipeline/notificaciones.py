"""Módulo para leer el JSON de la capa Gold y generar notificaciones formales en PDF (1 por hoja)."""

from datetime import datetime
import json
import os
import re
from fpdf import FPDF

MESES_ES = {
    1: "enero",
    2: "febrero",
    3: "marzo",
    4: "abril",
    5: "mayo",
    6: "junio",
    7: "julio",
    8: "agosto",
    9: "septiembre",
    10: "octubre",
    11: "noviembre",
    12: "diciembre",
}


def _fecha_larga_es() -> str:
    """Devuelve la fecha actual en formato '1 de diciembre del 2026'."""
    hoy = datetime.now()
    mes = MESES_ES[hoy.month]
    return f"{hoy.day} de {mes} del {hoy.year}"


def _limpiar_texto_latin1(texto: str) -> str:
    """Reemplaza comillas tipográficas y guiones largos para compatibilidad con Helvetica."""
    reemplazos = {
        "“": '"',
        "”": '"',
        "‘": "'",
        "’": "'",
        "—": "-",
        "–": "-",
    }
    for orig, dest in reemplazos.items():
        texto = texto.replace(orig, dest)
    return texto.encode("latin-1", errors="replace").decode("latin-1")


def _obtener_valor_flexible(registro: dict, posibles_claves: list[str], defecto: str = "") -> str:
    """Busca el primer valor no vacío entre una lista de posibles nombres de columna."""
    for clave in posibles_claves:
        if clave in registro and str(registro[clave]).strip() != "":
            return str(registro[clave]).strip()
    return defecto


def _dibujar_notificacion_en_pagina(pdf: FPDF, reg: dict, fecha_larga: str) -> None:
    """Agrega una nueva hoja A4 al PDF y dibuja en ella una única notificación completa."""
    manzana = _obtener_valor_flexible(reg, ["Manzana"], "S/D")
    casa = _obtener_valor_flexible(reg, ["Casa"], "S/D")
    titular = _obtener_valor_flexible(
        reg,
        ["Titular", "Nombre del titular", "Apellido y Nombre", "Nombre", "Contribuyente"],
        "S/D",
    )
    numero_cuenta = _obtener_valor_flexible(
        reg,
        ["Cuenta Completa", "N° de Cuenta", "Numero de Cuenta", "Cuenta"],
        "S/D",
    )
    fecha_convenio = _obtener_valor_flexible(
        reg,
        ["Fecha de firma convenio"],
        "",
    )
    cantidad_cuotas = _obtener_valor_flexible(
        reg,
        [
            "Cantidad de cuotas",
            "Cuotas",
            "Cantidad de meses que debe (se auto completa)",
            "Meses en mora",
            "Cuotas adeudadas",
        ],
        "S/D",
    )

    texto_fecha_convenio = (
        f"suscripto en fecha {fecha_convenio},"
        if fecha_convenio
        else "suscripto en fecha,"
    )

    # Garantiza exactamente 1 notificación por hoja
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)

    # 1. Lugar y fecha alineados a la derecha
    pdf.cell(
        w=0,
        h=8,
        text=_limpiar_texto_latin1(f"Ciudad de Caseros, {fecha_larga}"),
        align="R",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(14)

    # 2. Encabezado de cuenta, manzana/casa y titular
    pdf.cell(
        w=0,
        h=6,
        text=_limpiar_texto_latin1(f"Cuenta N°: {numero_cuenta}"),
        align="L",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.cell(
        w=0,
        h=6,
        text=_limpiar_texto_latin1(f"Manzana {manzana} Casa {casa}"),
        align="L",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(2)
    pdf.multi_cell(
        w=0,
        h=6,
        text=_limpiar_texto_latin1(titular),
        align="L",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(8)

    # 3. Cuerpo formal justificado con negrita en el convenio (comillas rectas ")
    cuerpo = (
        f"La Dirección de Hábitat, Vivienda y Regularización Dominial, en su carácter de autoridad de "
        f"aplicación, dependiente de la Dirección General de Desarrollo Humano y Hábitat del "
        f"Municipio de Tres de Febrero y con relación al convenio firmado entre la Municipalidad y Ud "
        f'titulado **"CONVENIO DE ADHESIÓN AL PROGRAMA DE REGULARIZACIÓN Y '
        f'TRANSFERENCIA DOMINIAL DEL BARRIO ALTOS DE PODESTA"** {texto_fecha_convenio} '
        f"que tiene como objetivo la transferencia del dominio de la vivienda atento que UD ha "
        f"incumplido con el pago de {cantidad_cuotas} cuotas. Asimismo intimamos fehacientemente a la "
        f"regularización de todas las sumas adeudadas en concepto de capital, más sus intereses, en "
        f"los próximos 180 días de recibida la presente, bajo apercibimiento de aplicar la cláusula "
        f"cuarta del convenio de adhesión al programa de acuerdo al artículo 13 de la ordenanza nro "
        f"3595/22, y se caduque el convenio mencionado en el párrafo ut supra de pleno derecho."
    )
    pdf.multi_cell(w=0, h=6, text=_limpiar_texto_latin1(cuerpo), align="J", markdown=True)
    pdf.ln(14)

    # 4. Cierre
    pdf.cell(w=0, h=6, text="Queda Ud. notificado.", align="L", new_x="LMARGIN", new_y="NEXT")


def generar_notificaciones_desde_json(
    nombre_base: str,
    carpeta_gold: str | None = None,
    archivos_individuales: bool = False,
) -> dict:
    """
    Lee el .json desde backend/data/gold/ y genera el PDF con exactamente 1 notificación por hoja.
    - Si archivos_individuales=False (por defecto): crea un único PDF multipágina (1 hoja = 1 persona).
    - Si archivos_individuales=True: crea un archivo .pdf separado por cada persona dentro de gold/pdfs/.
    """
    if carpeta_gold is None:
        ruta_pipeline = os.path.abspath(os.path.dirname(__file__))
        ruta_backend = os.path.abspath(os.path.join(ruta_pipeline, ".."))
        carpeta_gold = os.path.join(ruta_backend, "data", "gold")

    nombre_sin_ext = os.path.splitext(nombre_base)[0]
    ruta_json = os.path.join(carpeta_gold, f"{nombre_sin_ext}.json")

    if not os.path.isfile(ruta_json):
        raise FileNotFoundError(f"No se encontró el archivo JSON en Gold: {ruta_json}")

    with open(ruta_json, "r", encoding="utf-8") as archivo_json:
        registros = json.load(archivo_json)

    fecha_larga = _fecha_larga_es()

    if not archivos_individuales:
        pdf = FPDF(orientation="P", unit="mm", format="A4")
        pdf.set_margins(left=25, top=25, right=25)
        pdf.set_auto_page_break(auto=False)

        for reg in registros:
            _dibujar_notificacion_en_pagina(pdf, reg, fecha_larga)

        ruta_pdf = os.path.join(carpeta_gold, f"{nombre_sin_ext}_notificaciones.pdf")
        pdf.output(ruta_pdf)

        return {
            "ruta_pdf": ruta_pdf,
            "cantidad": len(registros),
            "fecha_creacion": fecha_larga,
        }

    carpeta_pdfs = os.path.join(carpeta_gold, f"{nombre_sin_ext}_pdfs")
    os.makedirs(carpeta_pdfs, exist_ok=True)

    for idx, reg in enumerate(registros, start=1):
        pdf_ind = FPDF(orientation="P", unit="mm", format="A4")
        pdf_ind.set_margins(left=25, top=25, right=25)
        pdf_ind.set_auto_page_break(auto=False)

        _dibujar_notificacion_en_pagina(pdf_ind, reg, fecha_larga)

        cuenta = _obtener_valor_flexible(reg, ["Cuenta Completa", "N° de Cuenta"], f"fila_{idx}")
        cuenta_limpia = re.sub(r"[^\w\-]", "_", cuenta)
        ruta_ind = os.path.join(carpeta_pdfs, f"Notificacion_Cuenta_{cuenta_limpia}.pdf")
        pdf_ind.output(ruta_ind)

    return {
        "ruta_pdf": carpeta_pdfs,
        "cantidad": len(registros),
        "fecha_creacion": fecha_larga,
    }