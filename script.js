const API_URL = 'http://localhost:8080/api';
let allPdfs = [];
let processedResults = [];

document.addEventListener('DOMContentLoaded', () => {
    // Inicializar UI
    document.getElementById('dropZone').innerHTML = `
        <i class="fas fa-folder-open fa-3x" style="color: #2563eb; margin-bottom: 20px;"></i>
        <h2>Directorio de PDFs Configurado</h2>
        <p class="path-display">/home/john/Música/Auto_Veloza1_Servicio_OPEN_iA_MOD3_modificado_Domingo26/PDFsVELOZA/</p>
        <button class="btn btn-primary" onclick="loadPdfs()">
            <i class="fas fa-search"></i> Buscar Archivos PDF
        </button>
        <p class="hint" id="fileCountHint">Haz clic para escanear la carpeta local</p>
    `;
});

async function loadPdfs() {
    try {
        const btn = document.querySelector('.btn-primary');
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Buscando...';

        const response = await fetch(`${API_URL}/pdfs`);
        const data = await response.json();

        if (data.success) {
            allPdfs = data.pdfs;
            document.getElementById('fileCountHint').textContent = `Se encontraron ${allPdfs.length} archivos PDF`;

            if (allPdfs.length > 0) {
                // Reemplazar botón por "Iniciar Proceso"
                document.getElementById('dropZone').innerHTML = `
                    <i class="fas fa-file-pdf fa-3x" style="color: #22c55e; margin-bottom: 20px;"></i>
                    <h2>${allPdfs.length} Archivos Encontrados</h2>
                    <p>Listo para procesar localmente</p>
                    <button class="btn btn-success" onclick="startLocalProcessing()">
                        <i class="fas fa-play"></i> Iniciar Procesamiento
                    </button>
                `;
            } else {
                alert('No se encontraron PDFs en la carpeta.');
            }
        } else {
            alert('Error al listar archivos: ' + data.error);
        }
    } catch (error) {
        console.error(error);
        alert('Error conectando con el servidor local. Asegúrate de ejecutar python3 local_server.py');
    } finally {
        const btn = document.querySelector('.btn-primary');
        if (btn) btn.disabled = false;
    }
}

async function startLocalProcessing() {
    document.querySelector('.upload-section').style.display = 'none';
    const processingSection = document.getElementById('processingSection');
    processingSection.style.display = 'block';

    const progressBar = document.getElementById('progressBar');
    const statusText = document.getElementById('statusText');

    processedResults = [];
    let processedCount = 0;

    for (const pdf of allPdfs) {
        statusText.textContent = `Procesando: ${pdf.name}...`;

        try {
            const response = await fetch(`${API_URL}/process-pdf`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ filename: pdf.name })
            });
            const result = await response.json();

            if (response.ok && result.success) {
                processedResults.push(result.data);
            } else {
                console.error(`Error en ${pdf.name}:`, result.error);

                let errorMsg = result.error || 'Error desconocido';

                // Manejo específico de errores de Cuota
                if (response.status === 402 || response.status === 404 || response.status === 500 || (result.is_quota_error)) {
                    statusText.textContent = '⛔ PROCESO DETENIDO: Sin saldo en IA';
                    statusText.style.color = 'red';
                    alert(`CRÍTICO: ${errorMsg}\n\nEl sistema se detendrá para evitar errores masivos. Por favor recargue sus créditos API.`);
                    break; // Detener el bucle para no seguir fallando
                }

                processedResults.push({
                    pdf_nombre: pdf.name,
                    error: errorMsg,
                    cotizacion: 'ERROR'
                });
            }
        } catch (e) {
            console.error(e);
            processedResults.push({
                pdf_nombre: pdf.name,
                error: 'Error de conexión',
                cotizacion: 'ERROR'
            });
        }

        processedCount++;
        const percent = (processedCount / allPdfs.length) * 100;
        progressBar.style.width = `${percent}%`;
    }

    statusText.textContent = 'Finalizado.';
    showResults(processedResults);
}

function showResults(data) {
    document.getElementById('processingSection').style.display = 'none';
    document.getElementById('resultsSection').style.display = 'block';

    const validCount = data.filter(d => !d.error).length;
    const errorCount = data.length - validCount;

    const preview = document.getElementById('dataPreview');
    preview.innerHTML = `
        <div style="text-align: center; margin-bottom: 20px;">
            <h3>Procesamiento Terminado</h3>
            <div style="display: flex; justify-content: center; gap: 20px; margin-top: 10px;">
                <span style="color: #22c55e;"><i class="fas fa-check"></i> ${validCount} Exitosos</span>
                <span style="color: #ef4444;"><i class="fas fa-times"></i> ${errorCount} Fallidos</span>
            </div>
        </div>
        <div style="max-height: 400px; overflow-y: auto;">
            <table style="width: 100%; border-collapse: collapse; font-size: 0.9em;">
                <thead>
                    <tr style="background: #f1f5f9; text-align: left;">
                        <th style="padding: 10px;">Archivo</th>
                        <th style="padding: 10px;">Cotización</th>
                        <th style="padding: 10px;">Cliente</th>
                        <th style="padding: 10px;">Total</th>
                        <th style="padding: 10px;">Confianza</th>
                    </tr>
                </thead>
                <tbody>
                    ${data.map(item => `
                        <tr style="border-bottom: 1px solid #eee;">
                            <td style="padding: 10px;">${item.pdf_nombre}</td>
                            <td style="padding: 10px;">${item.numero_cotizacion || '-'}</td>
                             <td style="padding: 10px;">${item.razon_social || '-'}</td>
                            <td style="padding: 10px;">${item.total || '-'}</td>
                            <td style="padding: 10px;">
                                <span style="background: ${item.confianza_extraccion > 0.8 ? '#dcfce7' : '#fee2e2'}; padding: 2px 6px; border-radius: 4px;">
                                    ${(item.confianza_extraccion * 100).toFixed(0)}%
                                </span>
                            </td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        </div>
    `;
}

function resetApp() {
    location.reload();
}


async function downloadReport() {
    try {
        const btn = document.querySelector('.btn-success');
        if (btn) {
            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generando...';
            btn.disabled = true;
        }

        const response = await fetch(`${API_URL}/generate-report`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ data: processedResults })
        });

        if (response.ok) {
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = "Extracción PDFs - Veloza.xlsx";
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            a.remove();
        } else {
            const errorText = await response.text();
            alert('Error generando reporte: ' + errorText);
        }
    } catch (error) {
        console.error(error);
        alert('Error descargando reporte: ' + error.message);
    } finally {
        const btn = document.querySelector('button.btn-success'); // Select the download button correctly
        if (btn) {
            btn.innerHTML = '<i class="fas fa-download"></i> Descargar Informe';
            btn.disabled = false;
        }
    }
}

