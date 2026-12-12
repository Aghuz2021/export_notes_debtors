"""Lee el CSV sucio, lo guarda en backend/data/, lo limpia/modela y lo exporta a backend/data/gold/."""

from io import BytesIO
import os
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import pandas as pd

from backend.pipeline.modelado import exportar_a_gold, modelar_datos
from backend.pipeline.notificaciones import generar_notificaciones_desde_json


app = FastAPI(title="Export_notes_Debtors")

# main.py y data están dentro de backend/
RUTA_BACKEND = os.path.abspath(os.path.dirname(__file__))
RUTA_RAIZ = os.path.abspath(os.path.join(RUTA_BACKEND, ".."))
RUTA_FRONTEND = os.path.join(RUTA_RAIZ, "frontend")
RUTA_UPLOADS = os.path.join(RUTA_BACKEND, "data")

app.mount("/static", StaticFiles(directory=RUTA_FRONTEND), name="static")
templates = Jinja2Templates(directory=RUTA_FRONTEND)


def guardar_csv(contenido_bytes: bytes, nombre_archivo: str) -> str:
    """Guarda el CSV sucio directamente en la carpeta existente backend/data/."""
    if not os.path.isdir(RUTA_UPLOADS):
        raise FileNotFoundError(f"La carpeta destino no existe: {RUTA_UPLOADS}")

    ruta_destino = os.path.join(RUTA_UPLOADS, nombre_archivo)
    with open(ruta_destino, "wb") as archivo_salida:
        archivo_salida.write(contenido_bytes)
    return ruta_destino


@app.get("/", response_class=HTMLResponse)
def portada():
    """Muestra la portada institucional con los objetivos del proyecto."""
    ruta_inicio = os.path.join(RUTA_FRONTEND, "inicio.html")
    if not os.path.isfile(ruta_inicio):
        archivos_en_frontend = os.listdir(RUTA_FRONTEND) if os.path.isdir(RUTA_FRONTEND) else "Carpeta no encontrada"
        return HTMLResponse(
            content=(
                f"<h3>No se encontró 'inicio.html'</h3>"
                f"<p><b>Ruta buscada:</b> {ruta_inicio}</p>"
                f"<p><b>Archivos actuales en frontend/:</b> {archivos_en_frontend}</p>"
            ),
            status_code=500,
        )
    return FileResponse(ruta_inicio)


@app.get("/generar", response_class=HTMLResponse)
def vista_generar(request: Request) -> HTMLResponse:
    """Muestra la vista de carga de CSV y previsualización."""
    try:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "nombre_archivo": None,
                "ruta_csv": None,
                # Datos crudos (Antes)
                "filas_crudo": 0,
                "columnas_crudo": [],
                "registros_crudo": [],
                # Datos limpios (Después)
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
    nombre_seguro = os.path.basename(archivo.filename or "datos.csv")
    try:
        # 1. Leer bytes una sola vez y cargar con Pandas
        contenido_bytes = archivo.file.read()
        if not contenido_bytes:
            raise ValueError("El archivo está vacío.")

        df_crudo = pd.read_csv(BytesIO(contenido_bytes))

        # 2. Guardar el archivo sucio en backend/data/
        ruta_csv_sucio = guardar_csv(
            contenido_bytes=contenido_bytes,
            nombre_archivo=nombre_seguro,
        )

        # 3. Limpiar y modelar el DataFrame
        df_limpio = modelar_datos(df_crudo.copy())

        # 4. Guardar CSV y JSON limpios en backend/data/gold/
        exportar_a_gold(df_limpio, nombre_base=nombre_seguro)

        # 5. Preparar datos CRUDOS (Antes) para la vista
        columnas_crudo = list(df_crudo.columns)
        registros_crudo = df_crudo.fillna("").to_dict(orient="records")
        filas_crudo = len(df_crudo)

        # 6. Preparar datos LIMPIOS (Después) para la vista
        columnas = list(df_limpio.columns)
        registros = df_limpio.fillna("").to_dict(orient="records")
        filas = len(df_limpio)

        contexto = {
            "nombre_archivo": nombre_seguro,
            "ruta_csv": ruta_csv_sucio,
            "filas_crudo": filas_crudo,
            "columnas_crudo": columnas_crudo,
            "registros_crudo": registros_crudo,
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
            "filas_crudo": 0,
            "columnas_crudo": [],
            "registros_crudo": [],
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


@app.post("/generar-notificaciones")
def generar_notificaciones(nombre_archivo: str = Form(...)):
    try:
        nombre_seguro = os.path.basename(nombre_archivo)

        resultado = generar_notificaciones_desde_json(
            nombre_base=nombre_seguro
        )

        return FileResponse(
            path=resultado["ruta_pdf"],
            media_type="application/pdf",
            filename=resultado["nombre_pdf"],
            content_disposition_type="attachment",
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error al generar las notificaciones: {e}",
        )