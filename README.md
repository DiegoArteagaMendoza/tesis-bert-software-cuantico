# Detección de tácticas de seguridad en software cuántico con CodeBERT y GraphCodeBERT

Código de la tesis de Magíster en Ciencias de la Computación (Universidad del Bío-Bío).

El proyecto ajusta (*fine-tuning*) dos modelos de código pre-entrenados, **CodeBERT** (`microsoft/codebert-base`) y
**GraphCodeBERT** (`microsoft/graphcodebert-base`), para clasificar fragmentos de código en **20 tácticas de seguridad**
(más una clase `unrelated`). Después usa esos modelos para buscar tácticas de seguridad en el código fuente de **50
proyectos de software cuántico** de código abierto. Por último, explica las predicciones con *Integrated Gradients* y
clasifica cada detección como verdadero positivo, parcial o falso positivo.

Tácticas: `3des`, `acl`, `aes`, `audit trail`, `blowfish`, `digest authentication`, `input validation`, `kerberos`,
`ldap`, `md5`, `oauth2`, `rsa`, `session management`, `sftp`, `sha256`, `sha512`, `ssh`, `tls`,
`token based authentication`, `vpn`.

---

## Flujo de trabajo

```
                 ┌──────────────────────────────┐
                 │ 00 Scraping de 50 proyectos  │──► datos/software_cuantico/
                 └──────────────────────────────┘
datos/dataset_seguridad/
        │
        ├──► 01 Entrenamiento CodeBERT ──────┐
        └──► 02 Entrenamiento GraphCodeBERT ─┤──► modelos/entrenados/<modelo>/pliegue_1..10, final/
                                             │
                   ┌─────────────────────────┴─────────────────────────┐
                   ▼                                                   ▼
     03 Inferencia sobre código crudo                 04 Inferencia sobre código normalizado
        resultados/inferencia/                           resultados/inferencia_preprocesada/
                   │                                                   │
                   └──────────────────────┬────────────────────────────┘
                                          ▼
                       05 Tabulación + explicabilidad (Integrated Gradients)
                          resultados/tabulacion/, resultados/explicabilidad/
                                          │
                                          ▼
                       06 Clasificación VP / Parcial / FP por patrones léxicos
                          resultados/patrones_vp/patrones_vp.sqlite
                                          │
                     ┌────────────────────┴────────────────────┐
                     ▼                                         ▼
            visor/ (explorador web)               scripts/vp/ (revisión manual + BPMN)
```

Ejecuta los notebooks en orden. Cada uno lee lo que escribió el anterior.

| # | Notebook | Qué hace | Entrada | Salida |
|---|---|---|---|---|
| 00 | [00_scrapping_proyectos_cuanticos.ipynb](notebooks/00_scrapping_proyectos_cuanticos.ipynb) | Descarga 50 repositorios de software cuántico de GitHub (29 del estudio original y 21 nuevos, elegidos con el criterio que documenta el notebook). Aplana los archivos (`src/a/b.py` → `src_a_b.py`) y calcula métricas de cada repositorio (estrellas, forks, PR, contribuidores) | GitHub | `datos/software_cuantico/`, `resultados/proyectos/` |
| 01 | [01_entrenamiento_codebert.ipynb](notebooks/01_entrenamiento_codebert.ipynb) | *Fine-tuning* de CodeBERT con validación cruzada estratificada de 10 pliegues. Luego entrena un **modelo final** con el 100 % del dataset, partiendo del mejor pliegue | `datos/dataset_seguridad/` | `modelos/entrenados/codebert-base/`, `resultados/entrenamiento/codebert-base/metricas_por_pliegue.csv` |
| 02 | [02_entrenamiento_graphcodebert.ipynb](notebooks/02_entrenamiento_graphcodebert.ipynb) | Lo mismo que el 01, con GraphCodeBERT | `datos/dataset_seguridad/` | `modelos/entrenados/graphcodebert-base/`, `resultados/entrenamiento/graphcodebert-base/` |
| 03 | [03_analisis_proyectos.ipynb](notebooks/03_analisis_proyectos.ipynb) | Clasifica cada archivo de los proyectos con el **código crudo**. Puede usar los 10 modelos de los pliegues o el modelo final (`VARIANTE`) | modelos + `datos/software_cuantico/` | `resultados/inferencia/<modelo>/<proyecto>/fold_N/result_*.txt` |
| 04 | [04_analisis_proyectos_preprocesado.ipynb](notebooks/04_analisis_proyectos_preprocesado.ipynb) | Repite el 03 tras **normalizar el código** al formato del dataset (separa camelCase, pasa a minúsculas, quita puntuación, números y palabras de una letra). Analiza el consenso entre pliegues y el ensamble de probabilidades, y compara con el 03 | modelos + `datos/software_cuantico/` | `resultados/inferencia_preprocesada/`, `resultados/analisis_preprocesado/` |
| 05 | [05_explicabilidad_y_tabulacion.ipynb](notebooks/05_explicabilidad_y_tabulacion.ipynb) | **Parte A:** cuenta las tácticas por proyecto y pliegue, genera matrices proyecto × táctica, compara los dos modelos y mide el efecto del preprocesado. **Parte B:** *Integrated Gradients* (Captum) sobre el dataset y sobre los archivos detectados, con la atribución agrupada por categoría de palabra | salidas de 03 y 04 + modelos | `resultados/tabulacion/`, `resultados/explicabilidad/` |
| 06 | [06_patrones_vp.ipynb](notebooks/06_patrones_vp.ipynb) | Busca patrones léxicos de verdaderos positivos en la ventana de 512 tokens que vio el modelo. Clasifica cada detección como **VP**, **Parcial** o **FP** y calcula su acertividad (votos de los pliegues y probabilidad). No necesita GPU | salidas de 03 y 04 | `resultados/patrones_vp/patrones_vp.{sqlite,xlsx}`, `detecciones_clasificadas.csv` |

### Herramientas complementarias

| Ruta | Uso |
|---|---|
| [visor/](visor/) | Explorador web local de `patrones_vp.sqlite`, para filtrar detecciones y ver sus evidencias. `python visor/servidor.py` y abrir http://localhost:8765 |
| [scripts/vp/generar_vp.py](scripts/vp/generar_vp.py) | Genera la planilla de revisión manual de los VP (`resultados/patrones_vp/revision_manual_vp.csv`), diagramas BPMN 2.0 y la figura de capas de la arquitectura de software cuántico. [render.sh](scripts/vp/render.sh) convierte las páginas a PNG con Chromium *headless* |
| [scripts/metodologia/generar_diagramas.py](scripts/metodologia/generar_diagramas.py) | Genera los diagramas de flujo y de secuencia de la metodología de selección de tácticas (HTML/SVG y PNG) |

---

## Resultados de la validación cruzada

Promedio de los 10 pliegues (desviación estándar entre paréntesis), con `resultados/entrenamiento/*/metricas_por_pliegue.csv`:

| Modelo | Accuracy | Precision | Recall | F1 |
|---|---|---|---|---|
| CodeBERT | 0,899 (0,013) | 0,900 (0,015) | 0,899 (0,013) | 0,896 (0,014) |
| GraphCodeBERT | 0,899 (0,013) | 0,902 (0,014) | 0,899 (0,013) | 0,897 (0,014) |

Las métricas son ponderadas por clase. El modelo final se entrena sin conjunto de validación, así que su desempeño
esperado es el que estima la validación cruzada.

---

## Instalación

Requiere Python 3.10 y una GPU NVIDIA con CUDA para entrenar e inferir (el notebook 06 y el visor funcionan sin GPU).

```bash
python3.10 -m venv .venv
source .venv/bin/activate
# PyTorch primero, con la rueda que corresponda a tu CUDA: https://pytorch.org/get-started/locally/
pip install torch --index-url https://download.pytorch.org/whl/cu124
pip install -r requirements.txt
python -m ipykernel install --user --name tesismagister --display-name "TesisMagister (.venv)"
```

El notebook 00 usa `git` para clonar los repositorios. Si se usa la API de GitHub, conviene definir un token antes de
abrir Jupyter (el token nunca se escribe en el código):

```bash
export GITHUB_TOKEN=<tu_token>
```

### Hardware usado

Portátil con NVIDIA RTX 3050 (6 GB de VRAM), 22 GB de RAM y 12 hilos. Para caber en 6 GB, los notebooks usan `fp16`,
batch 4 con acumulación de gradiente 4 (batch efectivo 16), *gradient checkpointing*, padding dinámico y checkpoints
que guardan solo los pesos. Con esa configuración cada pliegue tarda unos 18 minutos.

Hiperparámetros del entrenamiento: 5 épocas, LR 5e-5, *weight decay* 0,01, 500 pasos de *warmup*, `max_length` 512,
semilla 42. Modelo final: 3 épocas con LR 2e-5.

---

## Estructura de carpetas esperada

Los notebooks buscan la raíz del proyecto subiendo desde el directorio actual hasta encontrar una carpeta `datos/`, y
usan rutas relativas a esa raíz. **Los datos, los modelos y los resultados no están en el repositorio** (pesan unos
13 GB). Se generan con los notebooks o se colocan a mano:

```
.
├── notebooks/                 00 … 06 (este repositorio)
├── visor/                     (este repositorio)
├── scripts/                   (este repositorio)
├── requirements.txt           (este repositorio)
├── datos/                     no incluido
│   ├── dataset_seguridad/     20 CSV, uno por táctica (columnas id, text, question_code_type, tags, class)
│   └── software_cuantico/     los 50 proyectos aplanados (lo genera el notebook 00)
├── modelos/                   no incluido; lo generan 01 / 02 (unos 11 GB)
│   └── entrenados/<modelo>/pliegue_1 … pliegue_10, final/
└── resultados/                no incluido; lo generan 01 a 06
```

El dataset de tácticas de seguridad (`datos/dataset_seguridad/`) contiene, por táctica, fragmentos de código ya
normalizados (minúsculas, sin puntuación) etiquetados con la táctica o como `unrelated`.

---

## Notas metodológicas

Los notebooks son una versión local y corregida de los notebooks originales de Google Colab. Cambios relevantes:

1. **Clase `unrelated`:** se usan las filas `unrelated` reales de cada CSV. El original la construía a partir de las
   filas positivas.
2. **Pliegues independientes:** cada pliegue parte del checkpoint base. En el original el mismo modelo se reutilizaba
   entre pliegues y arrastraba lo aprendido.
3. **Integrated Gradients:** se atribuye sobre `word_embeddings`, con línea base `<pad>` y el modelo en `eval()`. El
   original atribuía sobre la salida completa de `embeddings`, con línea base de ceros y el modelo en `train()`.
4. **Preprocesado (notebook 04):** las reglas de normalización se dedujeron del propio dataset. El notebook comprueba
   que, aplicadas al dataset, lo dejan prácticamente idéntico.
5. **Clasificación VP / Parcial / FP (notebook 06):** es heurística y reproducible, y no sustituye la revisión manual.
   El notebook la contrasta con un conjunto de VP y FP de referencia.

Algunas celdas de Markdown citan documentos de análisis de la tesis (`documentacion/*.md`) que no forman parte de
este repositorio.
