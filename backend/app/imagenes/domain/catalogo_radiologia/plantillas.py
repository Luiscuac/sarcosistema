"""Campos y plantillas de informe organizados por regi?n anat?mica."""
from .modelos import Campo, Plantilla

CAMPOS_GENERALES = (
    Campo('tecnica', 'Técnica', ayuda='Proyecciones realizadas y condiciones del estudio. Se propone desde la adquisición registrada y es editable.'),
    Campo('indicacion', 'Indicación clínica', ayuda='Motivo del examen según la solicitud. Editable.'),
    Campo('comparacion', 'Comparación', ayuda='Estudios previos comparados con su fecha, o indique que no hay estudios previos disponibles.',
          frases=('No se dispone de estudios previos para comparación.',)),
    Campo('limitaciones', 'Limitaciones técnicas', ayuda='Rotación, inspiración insuficiente, movimiento, superposición, proyecciones no obtenidas.'),
    Campo('conclusion', 'Conclusión / impresión diagnóstica', ayuda='Obligatoria para validar. Redáctela usted; el sistema no propone diagnósticos.'),
    Campo('recomendaciones', 'Recomendaciones', ayuda='Solo cuando correspondan (correlación clínica, estudio complementario, control).'),
)

CLAVES_GENERALES = tuple(c.clave for c in CAMPOS_GENERALES)

_SIN_ALTERACIONES = 'Sin alteraciones radiológicas evidentes en este apartado.'

def _c(clave: str, titulo: str, ayuda: str = '', *frases: str) -> Campo:
    return Campo(clave, titulo, ayuda=ayuda, frases=frases or (_SIN_ALTERACIONES,))

_OTROS = _c('otros', 'Otros hallazgos', 'Hallazgos incidentales o fuera de los apartados anteriores.')

_PARTES_BLANDAS = _c('partes_blandas', 'Partes blandas', 'Aumento de volumen, gas, calcificaciones o cuerpos extraños radiopacos.')

_MATERIAL = _c('material', 'Material de osteosíntesis / dispositivos', 'Posición e integridad del material; aflojamiento o rotura.',
               'No se observa material de osteosíntesis.')

PLANTILLAS = {p.codigo: p for p in (
    Plantilla('torax', 'Tórax', (
        _c('campos_pulmonares', 'Campos pulmonares', 'Opacidades, consolidación, nódulos, patrón intersticial, hiperinsuflación.',
           'Campos pulmonares sin opacidades focales.'),
        _c('silueta_cardiomediastinica', 'Silueta cardiomediastínica', 'Tamaño y contornos cardíacos; valorar con cautela en proyección AP.'),
        Campo('indice_cardiotoracico', 'Índice cardiotorácico', tipo='medicion', unidad='', minimo=0.2, maximo=0.9,
              ayuda='Opcional. Solo interpretable en PA de buena calidad.'),
        _c('mediastino_hilios', 'Mediastino e hilios', 'Ensanchamiento, desviación traqueal, adenopatías hiliares.'),
        _c('pleura', 'Pleuras y senos costofrénicos', 'Derrame, engrosamiento, neumotórax.',
           'Senos costofrénicos libres.'),
        _c('diafragma', 'Diafragma y espacio subdiafragmático', 'Elevación, aire libre subdiafragmático.'),
        _c('osea', 'Estructuras óseas y partes blandas', 'Fracturas costales, lesiones líticas o blásticas, enfisema subcutáneo.'),
        _c('dispositivos', 'Dispositivos y catéteres', 'Tubos, catéteres, marcapasos: tipo y posición.',
           'No se observan dispositivos.'),
        _OTROS,
    )),
    Plantilla('parrilla_costal', 'Parrilla costal y esternón', (
        _c('arcos_costales', 'Arcos costales', 'Trazos de fractura, desplazamiento, callos, lesiones focales.'),
        _c('esternon', 'Esternón', 'Integridad cortical, alineación de segmentos, articulaciones esternoclaviculares.'),
        _c('pleura_pulmon', 'Pleura y pulmón visibles', 'Neumotórax, derrame o contusión asociados.'),
        _PARTES_BLANDAS, _OTROS,
    )),
    Plantilla('abdomen', 'Abdomen', (
        _c('gas_intestinal', 'Distribución del gas intestinal', 'Patrón inespecífico, ausencia de gas distal, gas en recto.'),
        _c('dilatacion_asas', 'Dilatación de asas', 'Intestino delgado o colon; calibre y distribución.'),
        Campo('calibre_maximo', 'Calibre máximo de asa', tipo='medicion', unidad='cm', minimo=0, maximo=20,
              ayuda='Opcional; indique el segmento medido en el texto.'),
        _c('niveles_hidroaereos', 'Niveles hidroaéreos', 'Solo evaluables en bipedestación o decúbito con rayo horizontal. Indique si la técnica no lo permite.'),
        _c('aire_libre', 'Aire libre / neumoperitoneo', 'Requiere técnica con rayo horizontal o tórax de pie.'),
        _c('calcificaciones', 'Calcificaciones', 'Litiasis renal o biliar, calcificaciones vasculares o pancreáticas.'),
        _c('cuerpos_extranos', 'Cuerpos extraños', 'Radiopacos: tipo y localización.', 'No se observan cuerpos extraños radiopacos.'),
        _c('organos_solidos', 'Siluetas de órganos sólidos y psoas', 'Hepatomegalia, esplenomegalia, borramiento del psoas.'),
        _c('osea', 'Estructuras óseas visibles', 'Columna lumbar y pelvis visibles.'),
        _OTROS,
    )),
    Plantilla('columna', 'Columna vertebral', (
        _c('alineacion', 'Alineación vertebral', 'Listesis, escoliosis, alineación de líneas espinales.'),
        _c('curvatura', 'Curvatura', 'Lordosis/cifosis fisiológica, rectificación o acentuación.'),
        Campo('angulo_cobb', 'Ángulo de Cobb', tipo='medicion', unidad='°', minimo=0, maximo=120,
              ayuda='Opcional; indique los niveles medidos en el texto.'),
        _c('cuerpos_vertebrales', 'Altura y morfología de cuerpos vertebrales', 'Acuñamientos, aplastamientos, lesiones focales.'),
        _c('espacios_discales', 'Espacios intervertebrales', 'Disminución de altura, vacío discal.'),
        _c('degenerativos', 'Cambios degenerativos', 'Osteofitos, esclerosis de platillos, artrosis facetaria.'),
        _c('elementos_posteriores', 'Pedículos y elementos posteriores', 'Integridad de pedículos, espondilólisis (en oblicuas).'),
        _c('lesiones_oseas', 'Lesiones óseas', 'Líticas, blásticas o fracturas.'),
        _PARTES_BLANDAS, _MATERIAL, _OTROS,
    )),
    Plantilla('pelvis_cadera', 'Pelvis y cadera', (
        _c('alineacion', 'Alineación y relaciones articulares', 'Congruencia coxofemoral, sínfisis y sacroilíacas.'),
        _c('integridad_osea', 'Integridad ósea', 'Fracturas de cuello femoral, trocantéricas, ramas pubianas, acetábulo.'),
        _c('espacio_articular', 'Espacio articular coxofemoral', 'Pinzamiento, simetría.'),
        _c('degenerativos', 'Cambios degenerativos', 'Osteofitos, esclerosis subcondral, quistes.'),
        _c('cabeza_femoral', 'Cabeza femoral', 'Esfericidad, densidad (necrosis avascular), epífisis en pediatría.'),
        _c('lesiones_oseas', 'Lesiones óseas focales', ''),
        _PARTES_BLANDAS, _MATERIAL, _OTROS,
    )),
    Plantilla('articulacion', 'Articulación periférica', (
        _c('alineacion', 'Alineación ósea y relaciones articulares', 'Luxación, subluxación, congruencia.'),
        _c('integridad_osea', 'Integridad de estructuras óseas', 'Trazos de fractura, desplazamiento, angulación, conminución.'),
        _c('espacios_articulares', 'Espacios articulares', 'Pinzamiento, simetría compartimental.'),
        _c('degenerativos', 'Cambios degenerativos', 'Osteofitos, esclerosis subcondral, geodas.'),
        _c('derrame', 'Derrame articular', 'Signos indirectos de derrame (p. ej. almohadillas grasas).'),
        _c('lesiones_oseas', 'Lesiones óseas focales', ''),
        _PARTES_BLANDAS, _MATERIAL, _OTROS,
    )),
    Plantilla('hueso_largo', 'Hueso largo', (
        _c('alineacion', 'Alineación', 'Angulación, rotación, acortamiento.'),
        _c('cortical_medular', 'Cortical y medular', 'Trazos de fractura, reacción perióstica, lesiones focales.'),
        _c('articulaciones_adyacentes', 'Articulaciones proximal y distal', 'Incluidas en el estudio: relaciones articulares.'),
        _PARTES_BLANDAS, _MATERIAL, _OTROS,
    )),
    Plantilla('mano_pie', 'Mano / pie', (
        _c('alineacion', 'Alineación y relaciones articulares', 'Luxaciones, deformidades (hallux valgus, desviación cubital).'),
        _c('integridad_osea', 'Integridad ósea', 'Fracturas de falanges, metacarpianos/metatarsianos, huesos del carpo/tarso.'),
        _c('espacios_articulares', 'Espacios articulares', 'Pinzamiento, erosiones.'),
        _c('degenerativos_inflamatorios', 'Cambios degenerativos o inflamatorios', 'Osteofitos, erosiones, osteopenia periarticular.'),
        _c('densidad_osea', 'Densidad ósea', ''),
        _PARTES_BLANDAS, _MATERIAL, _OTROS,
    )),
    Plantilla('craneo', 'Cráneo', (
        _c('boveda', 'Bóveda craneal', 'Trazos de fractura, lesiones líticas o blásticas, suturas.'),
        _c('base_silla', 'Base de cráneo y silla turca', ''),
        _c('calcificaciones', 'Calcificaciones intracraneales visibles', ''),
        _PARTES_BLANDAS, _OTROS,
    )),
    Plantilla('senos_paranasales', 'Senos paranasales', (
        _c('maxilares', 'Senos maxilares', 'Neumatización, engrosamiento mucoso, niveles hidroaéreos (solo en bipedestación), opacificación.'),
        _c('frontales', 'Senos frontales', ''),
        _c('etmoidales', 'Celdillas etmoidales', ''),
        _c('esfenoidal', 'Seno esfenoidal', 'Mejor valorado en lateral.'),
        _c('tabique_cornetes', 'Tabique nasal y cornetes', 'Desviación, hipertrofia.'),
        _c('paredes_oseas', 'Paredes óseas', 'Integridad, erosión.'),
        _OTROS,
    )),
    Plantilla('huesos_nasales', 'Huesos nasales', (
        _c('integridad', 'Integridad de huesos nasales', 'Trazos de fractura, desplazamiento, hundimiento.'),
        _c('espina_nasal', 'Espina nasal anterior y tabique', ''),
        _PARTES_BLANDAS, _OTROS,
    )),
    Plantilla('huesos_faciales', 'Huesos faciales', (
        _c('orbitas', 'Órbitas', 'Rebordes orbitarios, suelo de órbita.'),
        _c('cigomaticos', 'Arcos y huesos cigomáticos', ''),
        _c('maxilar_mandibula', 'Maxilar y mandíbula', 'Trazos de fractura, cóndilos.'),
        _c('senos', 'Senos maxilares', 'Hemoseno, nivel hidroaéreo en contexto traumático.'),
        _PARTES_BLANDAS, _OTROS,
    )),
    Plantilla('edad_osea', 'Edad ósea', (
        Campo('edad_cronologica', 'Edad cronológica', tipo='medicion', unidad='años', minimo=0, maximo=20),
        Campo('edad_osea', 'Edad ósea estimada', tipo='medicion', unidad='años', minimo=0, maximo=20),
        Campo('metodo', 'Método', tipo='opcion', opciones=('Greulich y Pyle', 'Tanner-Whitehouse (TW3)', 'Otro')),
        _c('nucleos_osificacion', 'Núcleos de osificación y fisis', 'Descripción de núcleos y estado de cartílagos de crecimiento.'),
        _OTROS,
    )),
    Plantilla('cuello_partes_blandas', 'Partes blandas de cuello / cavum', (
        _c('via_aerea', 'Vía aérea', 'Calibre traqueal y de la columna aérea faríngea.'),
        _c('adenoides', 'Tejido adenoideo', 'Relación adenoides-nasofaringe (opcional: cociente A/N).'),
        Campo('cociente_an', 'Cociente adenoides/nasofaringe', tipo='medicion', minimo=0, maximo=1.5,
              ayuda='Opcional (método de Fujioka).'),
        _c('prevertebral', 'Partes blandas prevertebrales', 'Grosor prevertebral.'),
        _c('cuerpos_extranos', 'Cuerpos extraños', '', 'No se observan cuerpos extraños radiopacos.'),
        _OTROS,
    )),
)}
