
import sys
import os
import json
import pandas as pd
from pathlib import Path
from flask import Flask, jsonify, send_from_directory, request
from flask_cors import CORS

# Agregar el directorio backend al path para importar módulos existentes
backend_path = Path(__file__).parent.parent / 'backend'
sys.path.append(str(backend_path))

# Importar lógica existente
try:
    from src.pdf_processor import PDFProcessor
    from src.multi_ai_extractor import MultiAIExtractor
    from src.config import config
    from src.logger import get_logger
except ImportError as e:
    print(f"Error importando módulos del backend: {e}")
    sys.exit(1)

app = Flask(__name__)
CORS(app)

# Configuración
# Configuración
PDF_DIR = Path("/home/john/Música/Auto_Veloza1_Servicio_OPEN_iA_MOD3_modificado_Domingo26/PDFsVELOZA")

# Configurar logging a archivo y consola
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(name)s | %(message)s',
    handlers=[
        logging.FileHandler("local_process.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("local_server")

logger.info(f"Iniciando servidor local. Directorio de PDFs: {PDF_DIR}")

# Inicializar procesadores
pdf_processor = PDFProcessor()
ai_extractor = MultiAIExtractor()

@app.route('/api/health')
def health():
    return jsonify({'status': 'ok', 'message': 'Servidor local activo'})

@app.route('/')
def index():
    return send_from_directory('.', 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    return send_from_directory('.', path)

@app.route('/api/pdfs', methods=['GET'])
def list_pdfs():
    """Lista todos los PDFs en el directorio configurado"""
    try:
        if not PDF_DIR.exists():
            return jsonify({'success': False, 'error': f"Directorio no encontrado: {PDF_DIR}"}), 404
        
        # Cargar historial de procesados
        history_path = PDF_DIR / 'processed_history.json'
        processed_files = {}
        if history_path.exists():
            try:
                with open(history_path, 'r') as f:
                    processed_files = json.load(f)
            except:
                pass

        pdfs = []
        for file_path in PDF_DIR.glob('*.pdf'):
            if file_path.name == 'processed_history.json': continue
            
            is_processed = file_path.name in processed_files
            status = 'processed' if is_processed else 'new'
            
            pdfs.append({
                'name': file_path.name,
                'path': str(file_path),
                'size': file_path.stat().st_size,
                'modified': file_path.stat().st_mtime,
                'status': status
            })
            
        logger.info(f"Listados {len(pdfs)} PDFs locales")
        return jsonify({'success': True, 'count': len(pdfs), 'pdfs': pdfs})
    except Exception as e:
        logger.error(f"Error listando PDFs: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/process-pdf', methods=['POST'])
def process_pdf():
    """Procesa un PDF específico"""
    data = request.json
    filename = data.get('filename')
    
    if not filename:
        return jsonify({'success': False, 'error': "Nombre de archivo requerido"}), 400
        
    file_path = PDF_DIR / filename
    
    if not file_path.exists():
        return jsonify({'success': False, 'error': "Archivo no encontrado"}), 404
        
    try:
        logger.info(f"Procesando PDF local: {filename}")
        
        # 1. Extraer texto
        text_result = pdf_processor.extract_text_auto(str(file_path))
        
        if not text_result['success']:
            return jsonify({
                'success': False, 
                'error': f"Error extrayendo texto: {text_result.get('error')}"
            }), 500
            
        # 2. Extraer información con IA
        extracted_data = ai_extractor.extract_from_text(text_result['text'], filename)
        
        # Verificar errores de cuota o API
        error_msg = extracted_data.get('error', '')
        if error_msg:
            logger.error(f"Error en extracción IA para {filename}: {error_msg}")
            
            # Detectar errores de cuota explícitos
            if "429" in error_msg or "quota" in error_msg.lower() or "credit" in error_msg.lower() or "balance" in error_msg.lower():
                 return jsonify({
                    'success': False, 
                    'error': f"Error de Cuota/Saldo en IA: {error_msg}",
                    'is_quota_error': True
                }), 402 # Payment Required
            
            # Otros errores, pero devolvemos lo que se pudo extraer (comportamiento resiliente) o fallamos?
            # En este caso, si fallaron todos los proveedores, es mejor reportar error.
            if "Todos los proveedores fallaron" in error_msg:
                 return jsonify({
                    'success': False, 
                    'error': f"Fallo en todos los proveedores IA: {error_msg}"
                }), 503
        
        # Guardar en historial solo si fue exitoso (o parcial)
        try:
            history_path = PDF_DIR / 'processed_history.json'
            processed_data = {}
            if history_path.exists():
                with open(history_path, 'r') as f:
                    processed_data = json.load(f)
            
            processed_data[filename] = {'processed_at': str(pd.Timestamp.now())}
            
            with open(history_path, 'w') as f:
                json.dump(processed_data, f, indent=2)
        except Exception as e:
            logger.error(f"Error guardando historial: {e}")

        return jsonify({
            'success': True,
            'data': extracted_data
        })
        
    except Exception as e:
        logger.exception(f"Error procesando {filename}: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/generate-report', methods=['POST'])
def generate_report():
    """Genera el reporte Excel con múltiples hojas"""
    try:
        import pandas as pd
        import io
        from flask import send_file
        
        data = request.json.get('data', [])
        
        if not data:
            return jsonify({'success': False, 'error': "No hay datos para generar el reporte"}), 400
            
        
        logger.info(f"Generando reporte con {len(data)} registros")
        
        # Mapping de columnas para formato profesional
        column_mapping = {
            'pdf_nombre': 'PDF Nombre',
            'cotizacion': 'COTIZACIÓN',
            'laboratorio': 'LABORATORIO',
            'codigo': 'CÓDIGO',
            'version': 'VERSIÓN',
            'fecha': 'FECHA',
            'numero_cotizacion': 'N° COTIZACIÓN',
            'fecha_solicitud': 'FECHA SOLICITUD',
            'razon_social': 'RAZÓN SOCIAL',
            'direccion': 'DIRECCIÓN',
            'telefono': 'TELÉFONO',
            'contacto': 'CONTACTO',
            'nombre_concepto_servicio': 'NOMBRE DEL CONCEPTO O SERVICIO',
            'observaciones': 'OBSERVACIONES',
            'confianza_extraccion': 'Confianza Extracción',
            'processed_at': 'Fecha Procesamiento'
        }

        # Convertir a DataFrame y Renombrar
        df = pd.DataFrame(data)
        
        # Asegurar que existan columnas aunque estén vacías
        for key in column_mapping.keys():
            if key not in df.columns:
                df[key] = ''

        df = df.rename(columns=column_mapping)
        
        # Seleccionar solo las columnas mapeadas (y extras si las hay, o filtrar)
        # Por seguridad mantenemos las mapeadas visibles primero
        ordered_columns = [v for k, v in column_mapping.items() if v in df.columns]
        df = df[ordered_columns]

        # Categorizar datos usando la columna renombrada
        cotizaciones = []
        informes = []
        otros = []
        
        for _, row in df.iterrows():
            tipo = str(row.get('COTIZACIÓN', '')).upper()
            if 'COTIZACIÓN' in tipo or 'COTIZACION' in tipo:
                cotizaciones.append(row)
            elif 'INFORME' in tipo:
                informes.append(row)
            else:
                otros.append(row)
        
        # Crear Excel en memoria
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            # Hoja Cotizaciones
            if cotizaciones:
                pd.DataFrame(cotizaciones).to_excel(writer, sheet_name='Cotizaciones', index=False)
            else:
                pd.DataFrame(columns=ordered_columns).to_excel(writer, sheet_name='Cotizaciones', index=False)
                
            # Hoja Informes_Lab (Plural para coincidir con archivo existente)
            if informes:
                pd.DataFrame(informes).to_excel(writer, sheet_name='Informes_Lab', index=False)
            else:
                pd.DataFrame(columns=ordered_columns).to_excel(writer, sheet_name='Informes_Lab', index=False)
                
            # Hoja Otros
            if otros:
                pd.DataFrame(otros).to_excel(writer, sheet_name='Otros', index=False)
            else:
                pd.DataFrame(columns=ordered_columns).to_excel(writer, sheet_name='Otros', index=False)
                
        output.seek(0)
        
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name='Extracción PDFs - Veloza.xlsx'
        )
        
    except Exception as e:
        logger.exception(f"Error generando reporte: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

if __name__ == '__main__':
    # Asegurar que el directorio existe
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    
    try:
        print(f"Servidor escuchando en http://localhost:8080")
        app.run(host='0.0.0.0', port=8080, debug=False)
    except Exception as e:
        logger.exception(f"Error fatal en el servidor: {e}")
        print(f"Error fatal: {e}")

