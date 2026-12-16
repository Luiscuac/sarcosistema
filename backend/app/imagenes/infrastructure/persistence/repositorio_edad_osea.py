"""Datos médicos de edad ósea; get_db administra la transacción."""
import json
from uuid import uuid4

from sqlalchemy import text

from app.imagenes.domain.edad_osea import (
    EdadOseaConflicto, EdadOseaInvalida, entrada_estudio, validar_revision,
)

ACCESO = '''FROM public.estudio_solicitado e
    JOIN public.tipo_estudio t ON t.id=e.tipo_estudio_id AND t.codigo='RX_EDAD_OSEA'
    JOIN public.servicio v ON v.id=e.servicio_id AND v.codigo='IMG'
    JOIN public.paciente p ON p.id=e.paciente_id
    JOIN public.radiologia_adquisicion q ON q.estudio_id=e.id AND q.estado='completada'
    WHERE e.estado IN ('resultado_en_preparacion', 'publicado')
      AND EXISTS (SELECT 1 FROM public.usuario u
        JOIN public.medico m ON m.trabajador_id=u.trabajador_id
        JOIN public.rol r ON r.id=u.rol_id AND r.codigo='medico'
        WHERE u.id=:usuario AND u.estado='activo' AND m.activo) '''


class RepositorioEdadOseaSql:
    def __init__(self, db):
        self.db = db

    async def listar(self, usuario_id, pagina=1, paciente_id=None):
        filas = await self.db.execute(text('''SELECT e.id, e.referencia, e.estado,
            p.id AS paciente_id, p.nombre_completo AS paciente, p.codigo_paciente,
            t.nombre AS estudio, q.fecha_hora_adquisicion ''' + ACCESO +
            (' AND p.id=:paciente ' if paciente_id is not None else '') +
            ' ORDER BY e.id DESC LIMIT 20 OFFSET :offset'),
            {'usuario': usuario_id, 'paciente': paciente_id, 'offset': (pagina - 1) * 20})
        return [dict(f) for f in filas.mappings()]

    async def detalle(self, estudio_id, usuario_id, bloquear=False):
        fila = (await self.db.execute(text('''SELECT e.id, e.referencia, e.estado,
            p.id AS paciente_id, p.nombre_completo, p.codigo_paciente, p.sexo, p.fecha_nacimiento,
            q.fecha_hora_adquisicion, q.lateralidad_realizada ''' + ACCESO +
            ' AND e.id=:estudio' + (' FOR SHARE OF e, p, q' if bloquear else '')),
            {'usuario': usuario_id, 'estudio': estudio_id})).mappings().first()
        if fila is None:
            return None
        imagenes = await self.db.execute(text('''SELECT a.id AS archivo_id, a.nombre_original,
            a.url_archivo, a.mime_type, a.tamano_bytes, a.hash_sha256, a.activo, ri.proyeccion_codigo
            FROM public.archivo_imagen a JOIN public.informe_imagen i ON i.id=a.informe_id
            LEFT JOIN public.radiologia_imagen ri ON ri.archivo_imagen_id=a.id AND ri.estudio_id=i.estudio_id
            WHERE i.estudio_id=:estudio AND a.activo AND i.id=(SELECT id FROM public.informe_imagen
                WHERE estudio_id=:estudio ORDER BY numero_version DESC LIMIT 1)
            ORDER BY a.id''' + (' FOR SHARE OF a, i' if bloquear else '')), {'estudio': estudio_id})
        # Se expone únicamente el informe publicado; jamás su borrador ni el historial técnico.
        informe = await self.db.scalar(text('''SELECT descripcion_texto FROM public.informe_imagen
            WHERE estudio_id=:estudio AND estado='publicado' ORDER BY numero_version DESC LIMIT 1'''),
            {'estudio': estudio_id})
        return {
            'id': fila['id'], 'referencia': fila['referencia'], 'estado': fila['estado'],
            'paciente': {k: fila[k] for k in ('paciente_id', 'nombre_completo', 'codigo_paciente', 'sexo', 'fecha_nacimiento')},
            'adquisicion': {k: fila[k] for k in ('fecha_hora_adquisicion', 'lateralidad_realizada')},
            'imagenes': [dict(i) for i in imagenes.mappings()], 'informe_publicado': informe,
        }

    async def _revisiones(self, analisis):
        if analisis is None:
            return None
        dato = dict(analisis)
        filas = await self.db.execute(text('''SELECT version, decision, motivo, edad_corregida_meses,
            usuario_id, fecha FROM public.edad_osea_revision WHERE analisis_id=:id ORDER BY version DESC'''),
            {'id': dato['id']})
        dato['revisiones'] = [dict(f) for f in filas.mappings()]
        dato['version_revision'] = dato['revisiones'][0]['version'] if dato['revisiones'] else 0
        return dato

    async def por_clave(self, usuario_id, clave):
        fila = (await self.db.execute(text('SELECT * FROM public.edad_osea_analisis WHERE solicitado_por=:u AND clave=:c'),
                                      {'u': usuario_id, 'c': clave})).mappings().first()
        return await self._revisiones(fila)

    async def historial(self, estudio_id, usuario_id):
        filas = (await self.db.execute(text('''SELECT * FROM public.edad_osea_analisis
            WHERE estudio_id=:e AND solicitado_por=:u ORDER BY creado_en DESC, id DESC'''),
            {'e': estudio_id, 'u': usuario_id})).mappings().all()
        return [await self._revisiones(f) for f in filas]

    async def _vigente(self, estudio_id, usuario_id, archivo_id, huella):
        detalle = await self.detalle(estudio_id, usuario_id, bloquear=True)
        try:
            actual = entrada_estudio(detalle, archivo_id)[1] if detalle else None
        except (EdadOseaInvalida, LookupError):
            actual = None
        if actual != huella:
            raise EdadOseaConflicto('La placa o los datos del paciente cambiaron. Recarga y solicita una nueva estimación.')

    async def guardar(self, estudio_id, usuario_id, clave, entrada, huella, meses, resultado, modelo):
        await self._vigente(estudio_id, usuario_id, entrada['archivo_id'], huella)
        await self.db.execute(text('''INSERT INTO public.edad_osea_analisis
            (id, estudio_id, archivo_id, solicitado_por, clave, entrada, huella_entrada,
             edad_osea_meses, edad_cronologica_meses, modelo)
            VALUES (:id,:e,:a,:u,:c,CAST(:entrada AS jsonb),:huella,:edad,:meses,:modelo)
            ON CONFLICT (solicitado_por,clave) DO NOTHING'''),
            {'id': uuid4(), 'e': estudio_id, 'a': entrada['archivo_id'], 'u': usuario_id, 'c': clave,
             'entrada': json.dumps(entrada), 'huella': huella, 'edad': round(resultado), 'meses': meses, 'modelo': modelo})
        dato = await self.por_clave(usuario_id, clave)
        if dato['estudio_id'] != estudio_id or dato['huella_entrada'] != huella:
            raise EdadOseaConflicto('La clave del reintento ya corresponde a otros datos.')
        return dato

    async def revisar(self, estudio_id, analisis_id, usuario_id, version, decision, motivo, edad_corregida_meses):
        validar_revision(decision, motivo, edad_corregida_meses)
        analisis = (await self.db.execute(text('''SELECT * FROM public.edad_osea_analisis
            WHERE id=:id AND estudio_id=:e AND solicitado_por=:u FOR UPDATE'''),
            {'id': analisis_id, 'e': estudio_id, 'u': usuario_id})).mappings().first()
        if analisis is None:
            raise LookupError('Estimación no encontrada para tu cuenta.')
        await self._vigente(estudio_id, usuario_id, analisis['archivo_id'], analisis['huella_entrada'])
        dato = await self._revisiones(analisis)
        if dato['version_revision'] != version:
            raise EdadOseaConflicto('La revisión cambió. Recarga antes de guardar; tu texto no se ha enviado.')
        await self.db.execute(text('''INSERT INTO public.edad_osea_revision
            (analisis_id,usuario_id,version,decision,motivo,edad_corregida_meses)
            VALUES (:id,:u,:v,:d,:m,:edad)'''),
            {'id': analisis_id, 'u': usuario_id, 'v': version + 1, 'd': decision,
             'm': motivo.strip(), 'edad': edad_corregida_meses})
        return await self._revisiones(analisis)
