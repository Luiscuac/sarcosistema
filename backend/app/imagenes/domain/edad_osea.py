"""Reglas de la estimación experimental y su revisión médica."""
import hashlib
import json


class EdadOseaInvalida(ValueError):
    pass


class EdadOseaConflicto(ValueError):
    pass


def entrada_estudio(detalle, archivo_id):
    imagen = next((i for i in detalle['imagenes'] if i['archivo_id'] == archivo_id), None)
    if imagen is None:
        raise LookupError('La placa seleccionada ya no está disponible en este estudio.')
    if imagen['proyeccion_codigo'] != 'PA' or imagen['mime_type'] not in ('image/png', 'image/jpeg'):
        raise EdadOseaInvalida('Selecciona una placa PNG o JPEG con proyección PA.')
    adquisicion, paciente = detalle['adquisicion'], detalle['paciente']
    if adquisicion.get('lateralidad_realizada') in ('derecha', 'bilateral'):
        raise EdadOseaInvalida('La adquisición debe corresponder a mano y muñeca izquierdas.')
    toma, nacimiento = adquisicion.get('fecha_hora_adquisicion'), paciente.get('fecha_nacimiento')
    if not toma or not nacimiento or paciente.get('sexo') not in ('F', 'M'):
        raise EdadOseaInvalida('Verifica las fechas y el sexo registrado antes de estimar.')
    fecha = toma.date()
    meses = 12 * (fecha.year - nacimiento.year) + fecha.month - nacimiento.month - (fecha.day < nacimiento.day)
    if not 0 <= meses < 216:
        raise EdadOseaInvalida('El asistente está limitado a estudios pediátricos.')
    entrada = {
        'archivo_id': archivo_id, 'archivo_sha256': imagen['hash_sha256'],
        'sexo': paciente['sexo'], 'nacimiento': nacimiento.isoformat(),
        'fecha_adquisicion': toma.isoformat(), 'proyeccion': imagen['proyeccion_codigo'],
        'lateralidad': adquisicion.get('lateralidad_realizada'),
    }
    huella = hashlib.sha256(json.dumps(entrada, sort_keys=True).encode()).hexdigest()
    return entrada, huella, meses


def validar_revision(decision, motivo, edad_corregida_meses):
    if decision not in ('aceptada_como_propuesta', 'corregida', 'rechazada'):
        raise EdadOseaInvalida('Selecciona cómo valoras la estimación.')
    if decision != 'aceptada_como_propuesta' and not motivo.strip():
        raise EdadOseaInvalida('Explica el motivo de la corrección o del rechazo.')
    if decision == 'corregida' and edad_corregida_meses is None:
        raise EdadOseaInvalida('Registra tu estimación corregida en meses.')
    if decision != 'corregida' and edad_corregida_meses is not None:
        raise EdadOseaInvalida('Solo una corrección puede incluir otra edad ósea.')
