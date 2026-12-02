"""Lee el CSV sucio, lo guarda en backend/data/, lo limpia/modela y lo exporta a backend/data/gold/."""

from io import BytesIO
import os
from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import pandas as pd

try:
    from backend.pipeline.modelado import exportar_a_gold, modelar_datos
    from backend.pipeline.notificaciones import generar_notificaciones_desde_json
except ImportError:
    from pipeline.modelado import exportar_a_gold, modelar_datos
    from pipeline.notificaciones import generar_notificaciones_desde_json

app = FastAPI(title="Export_notes_Debtors")

# main.py y data están dentro de backend/
RUTA_BACKEND = os.path.abspath(os.path.dirname(__file__))
RUTA_RAIZ = os.path.abspath(os.path.join(RUTA_BACKEND, ".."))
RUTA_FRONTEND = os.path.join(RUTA_RAIZ, "frontend")
RUTA_UPLOADS = os.path.join(RUTA_BACKEND, "data")

app.mount("/static", StaticFiles(directory=RUTA_FRONTEND), name="static")
templates = Jinja2Templates(directory=RUTA_FRONTEND)


def guardar_csv_en_uploads(contenido_bytes: bytes, nombre_archivo: str) -> str:
    """Guarda el CSV sucio directamente en la carpeta existente backend/data/."""
    if not os.path.isdir(RUTA_UPLOADS):
        raise FileNotFoundError(f"La carpeta destino no existe: {RUTA_UPLOADS}")

    ruta_destino = os.path.join(RUTA_UPLOADS, nombre_archivo)
    with open(ruta_destino, "wb") as archivo_salida:
        archivo_salida.write(contenido_bytes)
    return ruta_destino


@app.get("/", response_class=HTMLResponse)
def inicio(request: Request) -> HTMLResponse:
    """Muestra la vista inicial."""
    try:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "nombre_archivo": None,
                "ruta_csv": None,
                "filas": 0,
                "columnas": [],
                "registros": [],
                "pdf_generado": None,
                "error": None,
            },
        )
    except Exception as exc:
        return HTMLResponse(content=f"Error al cargar index.html: {exc}", status_code=500)


@app.post("/cargar-csv", response_class=HTMLResponse)
def cargar_csv(
    request: Request,
    archivo: UploadFile = File(...),
) -> HTMLResponse:
    """
    1. Lee el CSV sucio
    2. Lo guarda en backend/data/
    3. Lo limpia y modela
    4. Guarda el CSV y JSON limpios en backend/data/gold/
    5. Prepara los datos limpios para la vista
    """
    nombre_seguro = os.path.basename(archivo.filename or "datos.csv")
    try:
        # 1. Leer bytes una sola vez y cargar con Pandas
        contenido_bytes = archivo.file.read()
        if not contenido_bytes:
            raise ValueError("El archivo está vacío.")

        df_crudo = pd.read_csv(BytesIO(contenido_bytes))

        # 2. Guardar el archivo sucio en backend/data/
        ruta_csv_sucio = guardar_csv_en_uploads(
            contenido_bytes=contenido_bytes,
            nombre_archivo=nombre_seguro,
        )

        # 3. Limpiar y modelar el DataFrame
        df_limpio = modelar_datos(df_crudo)

        # 4. Guardar CSV y JSON limpios en backend/data/gold/
        exportar_a_gold(df_limpio, nombre_base=nombre_seguro)

        # 5. Preparar datos limpios para mostrar en la vista
        columnas = list(df_limpio.columns)
        registros = df_limpio.fillna("").to_dict(orient="records")
        filas = len(df_limpio)

        contexto = {
            "nombre_archivo": nombre_seguro,
            "ruta_csv": ruta_csv_sucio,
            "filas": filas,
            "columnas": columnas,
            "registros": registros,
            "pdf_generado": None,
            "error": None,
        }
    except Exception as exc:
        contexto = {
            "nombre_archivo": nombre_seguro,
            "ruta_csv": None,
            "filas": 0,
            "columnas": [],
            "registros": [],
            "pdf_generado": None,
            "error": f"No se pudo procesar o guardar el CSV: {exc}",
        }

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context=contexto,
    )

@app.post("/generar-notificaciones", response_class=HTMLResponse)
def generar_notificaciones(
    request: Request,
    nombre_archivo: str = Form(...),
) -> HTMLResponse:
    """Lee el JSON de backend/data/gold/ y genera el PDF con las notificaciones."""
    nombre_seguro = os.path.basename(nombre_archivo)
    try:
        resultado = generar_notificaciones_desde_json(nombre_base=nombre_seguro)

        nombre_sin_ext = os.path.splitext(nombre_seguro)[0]
        ruta_csv_gold = os.path.join(RUTA_UPLOADS, "gold", f"{nombre_sin_ext}.csv")
        df_gold = pd.read_csv(ruta_csv_gold)

        mensaje_exito = (
            f"Se generaron {resultado['cantidad']} notificaciones en PDF con fecha "
            f"{resultado['fecha_creacion']} en: {resultado['ruta_pdf']}"
        )

        contexto = {
            "nombre_archivo": nombre_seguro,
            "ruta_csv": ruta_csv_gold,
            "filas": len(df_gold),
            "columnas": list(df_gold.columns),
            "registros": df_gold.fillna("").to_dict(orient="records"),
            "pdf_generado": mensaje_exito,
            "error": None,
        }
    except Exception as exc:
        contexto = {
            "nombre_archivo": nombre_seguro,
            "ruta_csv": None,
            "filas": 0,
            "columnas": [],
            "registros": [],
            "pdf_generado": None,
            "error": f"No se pudieron generar las notificaciones: {exc}",
        }

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context=contexto,
    )