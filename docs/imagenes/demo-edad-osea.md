# Demostración de edad ósea en Rayos X

El estudio `RX_EDAD_OSEA` ofrece una estimación experimental a partir de una
placa pediátrica PA de mano y muñeca izquierdas. El cálculo se ejecuta en CPU y
el resultado se muestra junto a la placa **en el espacio del médico**.
Rayos X carga la imagen y completa la adquisición. El médico solicita la IA y
guarda su revisión por separado del informe radiológico y del diagnóstico.

## Preparar el equipo

Desde `backend/`, instala las dependencias opcionales en el entorno habitual y
prepara los pesos una sola vez. La segunda instalación reutiliza el Torch en CPU.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-radiologia-cpu.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-edad-osea.txt
.\.venv\Scripts\python.exe -m scripts.preparar_edad_osea --descargar
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Activa `RADIOLOGY_BONE_AGE_ENABLED=true` al arrancar el backend local. El
archivo de ejemplo lo deja desactivado. La función es independiente del
asistente de tórax. Inicia el frontend y PostgreSQL siguiendo el README y usa
una base local migrada. Los pesos se verifican otra vez al cargarlos y la
inferencia funciona con los archivos locales. El informe manual sigue
disponible si falla la estimación.

## Recorrido para presentar

1. **Médico:** desde la ficha de un paciente ficticio menor de 18 años, solicita **Radiografía para edad ósea** en la sección Rayos X. Se utiliza el sexo registrado como entrada del modelo.
2. **Rayos X:** en **Adquisición**, carga una placa pública RSNA, asigna **PA**, registra la fecha de toma y completa la adquisición. No tiene acceso a ejecutar ni revisar la IA. El informe radiológico conserva su flujo manual.
3. **Médico:** abre **Rayos X → Edad ósea** en su menú, o **Abrir edad ósea** desde la ficha del paciente. La placa está disponible desde que se completa la adquisición; no se exige publicar el informe ni se expone su borrador.
4. Selecciona la placa, confirma que es PA de mano y muñeca izquierdas y pulsa **Estimar edad ósea**. Se muestran la edad ósea estimada y la cronológica a la fecha de toma.
5. En **Tu revisión médica**, elige **Aceptar como apoyo**, **Corregir la edad estimada** (meses enteros y motivo) o **Descartar la estimación** (motivo). Pulsa **Guardar revisión médica**. Puedes posponerla con **Revisar más tarde**.
6. Al volver al estudio persisten la estimación y tus revisiones, con fecha y versión. Una revisión nueva conserva las anteriores. No se copia ni se publica ningún diagnóstico o informe automáticamente.

El asistente admite PNG/JPEG de 8 bits, mano y muñeca izquierdas, proyección PA y edad cronológica inferior a 18 años. No admite DICOM en esta fase.

La pantalla concentra placa, resultado y revisión. **Datos del estudio** permite
consultar la identificación sin salir de la evaluación. El modelo y la fecha del
cálculo están en **Detalles de la estimación**; las versiones anteriores se consultan
en **Historial de estimaciones**. El visor incluye ayuda desplegable y controles
de brillo, contraste y zoom que no modifican la entrada de la IA. El diseño se
comprobó en Chrome a 1440, 1024, 390 y 360 píxeles, incluidos los ajustes abiertos,
la corrección en meses, el guardado, los desplegables y la navegación desde la lista.

### Acceso y trazabilidad

La API médica está en `/imagenes/edad-osea/estudios`: listado (filtro opcional
`paciente_id`), detalle, archivos, `/{id}/estimaciones` y
`/{id}/estimaciones/{analisis_id}/revision`. Se retiró el endpoint de estimación
del router de radiología convencional. Tanto la interfaz como la API excluyen al rol `rayos_x`.
Como en tórax, los médicos activos pueden consultar los estudios disponibles;
cada médico ve y revisa sus propias estimaciones. Las rutas de descarga generales
siguen exigiendo publicación; la ruta médica específica solo admite las placas
activas del estudio de edad ósea con adquisición completada.

La migración incremental `20261215_0023`, sobre `20261121_0022`, agrega
`edad_osea_analisis` y `edad_osea_revision`. Conserva modelo, archivo, huella de
entrada, edad cronológica, usuario, fecha y versiones. Los registros son históricos
y la base impide modificarlos o eliminarlos. Se comprueba la integridad del archivo
antes de inferir; los reintentos usan una clave idempotente. Si cambia la placa,
el sexo, el nacimiento, la fecha de toma o la lateralidad, el resultado anterior
se marca como no vigente y no se puede revisar. El control de versión evita
sobrescribir revisiones guardadas desde otra pestaña.

Para el ejemplo de la demostración se usó la placa **14578** del conjunto de
validación de RSNA. Su etiqueta de referencia es **120 meses** y la estimación
local redondeada con el nuevo modelo es **122 meses**. Para mostrar un error
del modelo actual, el caso **4432** de prueba tiene **112,02 meses** en la etiqueta
frente a **132,89 meses** estimados.
Los identificadores son los del dataset y la edad cronológica que se muestra
en SarcoSistema pertenece al paciente ficticio creado para ensayar la pantalla.

## Evaluación local

El modelo integrado es [Ian Pan, ensamble de tres ConvNeXtV2 Tiny](https://huggingface.co/ianpan/bone-age),
revisión `ac5c95d`, con placa completa y redimensionamiento conservando proporciones.
Se verificó la equivalencia numérica de las capas originales y las adaptadas
en ocho comparaciones, con diferencia máxima de **0 meses**.

La primera prueba de 24 placas de validación con Thyrops tuvo un MAE de 15,16
meses. El segundo candidato, Medilab, obtuvo 12,95 en esas mismas placas.
Ian Pan utiliza los 14.036 casos originales de entrenamiento/validación, así
que la comparación posterior se trasladó a las **200 placas de prueba**
del desafío. Se verificó que sus identificadores no aparecen en
`data/splits.csv` del repositorio de entrenamiento de Ian Pan.

Se cruzaron las anotaciones publicadas en `aimi-bonn/Deeplasia/data/rsna_test.csv`
y `bone2gene/deeplasia-service/streamlit/tests/annotation_bone_age_test_data_set.csv`.
Coincidieron sexo y edad ósea para los 200 casos. Cada imagen descargada se
verificó y se registró su SHA-256 en un manifiesto local.

Antes de medir se fijó semilla 1701 y una selección por sexo y cuatro tramos
de edad ósea. Los grupos aportan hasta cinco casos cada uno, por lo que
quedaron **39 para seleccionar** y **161 para confirmar**.
Se eligió la variante con menor MAE en selección. La variante integrada se
mantuvo después de observar la confirmación.

| Candidato | MAE selección, 39 casos | MAE confirmación, 161 casos |
| --- | ---: | ---: |
| Thyrops original | 10,19 meses | 8,49 meses |
| Medilab ConvNeXt Tiny | 12,94 meses | 11,33 meses |
| Ian Pan, placa completa, integrado | **3,50 meses** | **4,64 meses** |
| Ian Pan con ajuste de histograma | 3,65 meses | 4,51 meses |

La comparación se ejecutó en GPU para Thyrops e Ian Pan y CPU para Medilab,
en FP32. La aplicación conserva inferencia en CPU. Son métricas retrospectivas
del conjunto RSNA, con evaluación externa en población del hospital pendiente.

| Resultado | Valor |
| --- | ---: |
| Placas de confirmación procesadas | 161 de 161 |
| Error absoluto medio | 4,64 meses |
| Dentro de ±6 meses | 112 de 161 |
| Dentro de ±12 meses | 158 de 161 |
| Mayor error absoluto | 20,87 meses |
| MAE en F / M | 4,67 / 4,61 meses |

En el equipo local, una medición de 12 placas con cuatro hilos y el
modelo integrado dio **1,18 s de mediana en CPU**. La primera predicción
individual, incluyendo carga del modelo, tardó **7,86 s**. La medición
inicial de Thyrops había dado 7,96 s de mediana en 24 placas diferentes.

El MAE descriptivo sobre las 200 placas es 4,42 meses. El valor reservado de
161 casos es el resultado principal. Los agregados, la comparación de
modelos y los hashes del plan y las anotaciones están en
[`evaluacion-edad-osea.json`](evaluacion-edad-osea.json).

## Verificación de la integración

El 15/12/2026 se ensayó el flujo médico en Chrome con FastAPI, modelo real en CPU
y PostgreSQL aislado migrado. La placa 14578 produjo 122 meses; una corrección
ficticia a 120 meses se guardó y persistió al recargar, conservando el resultado
de la IA. Se verificaron la entrada desde la ficha del paciente, la protección
de una revisión sin guardar al navegar, la carga visible de la placa en escritorio
y móvil (390 px), y la ausencia de la IA en la pantalla del personal de Rayos X.

Las **24 pruebas específicas de API y PostgreSQL** aprobaron. Cubren permisos,
adquisición pendiente, archivos ajenos, integridad, reintentos, revisión histórica,
versiones en conflicto, separación entre médicos y cambios de entrada durante
la inferencia. La suite completa, antes de agregar los dos últimos casos de
aislamiento/cambio de entrada, dio **582 aprobadas, 33 omitidas y dos fallos**
previos de extracción de Ecografía (`_validar_rol` recibe dos argumentos).
El arranque de `app.main` conserva Torch sin cargar; `pip check` no encontró conflictos.

Frontend: tres pruebas específicas nuevas aprobadas, compilación y lint de los
archivos modificados aprobados. La suite general dio **129 aprobadas y cuatro fallos**
previos de codificación de texto esperado en Ecografía. El lint global mantiene
cuatro errores previos de `AbortController` en Ecografía/Enfermería. El build
mantiene la advertencia de tamaño de bundle. No se considera una validación clínica.

## Repetir la comparación

El script de comparación usa los pesos de los tres modelos en
`.models/edad-osea/`, las placas en `.datasets/edad-osea/rsna-test/` y los
CSV de origen en `.datasets/edad-osea/originales/`. Genera
`plan-reservado.json` y verifica que coincida si ya existe. Guarda las
predicciones por caso en `reservado-seleccion.json` y `reservado-confirmacion.json`.

```powershell
.\.venv-gpu\Scripts\python.exe -m scripts.comparar_edad_osea seleccion --device cuda
.\.venv-gpu\Scripts\python.exe -m scripts.comparar_edad_osea confirmacion --device cuda
```

Con el ZIP oficial en `.datasets/edad-osea/rsna-validacion.zip`, reproduce el
reporte por caso, sexo y tramo de edad ósea. El programa abre el archivo oficial
con sus dos ZIP internos y usa las edades de referencia incluidas en él.

```powershell
.\.venv\Scripts\python.exe -m scripts.edad_osea evaluar .datasets/edad-osea/rsna-validacion.zip --muestra 24 --semilla 71 --salida .datasets/edad-osea/resultados.json
.\.venv\Scripts\python.exe -m scripts.edad_osea predecir .datasets/edad-osea/RSNA-14578.png --sexo F
```

Modelo integrado y capas adaptadas bajo Apache-2.0, con atribución a Ian Pan:
[modelo publicado](https://huggingface.co/ianpan/bone-age) y
[código de entrenamiento y particiones](https://github.com/i-pan/bone-age-prediction).
La copia de la licencia está en [Apache-2.0](licencias/Apache-2.0.txt).
Los candidatos de comparación son
[Thyrops](https://huggingface.co/karimii0214/Thyrops_ConvNext-base_RSNA) y
[Medilab](https://huggingface.co/mikerubini/boneage).
Datos: **RSNA Pediatric Bone Age Challenge**, Halabi SS et al.,
[The RSNA Pediatric Bone Age Machine Learning Challenge](https://doi.org/10.1148/radiol.2018180736).
Consulta los [términos de uso y atribución de RSNA](https://www.rsna.org/artificial-intelligence/ai-image-challenge/rsna-pediatric-bone-age-challenge-2017)
antes de distribuir imágenes. Mantén el ZIP, los pesos y los archivos de ensayo fuera de Git.
