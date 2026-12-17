import json

from sqlalchemy import text

from app.consultas.infrastructure.persistence.repository import SqlAlchemyConsultaRepository
from app.consultas.infrastructure.persistence.repositorio_guias import RepositorioGuiasClinicas


def _texto(valor) -> str:
    if isinstance(valor, (dict, list)):
        return json.dumps(valor, ensure_ascii=False, sort_keys=True)
    return str(valor)


def _materializar_documentos(agrupados: dict) -> list[dict]:
    documentos = []
    for documento in agrupados.values():
        documento['contenido'] = '\n'.join(documento.pop('lineas'))
        documento.pop('parametros', None)
        documentos.append(documento)
    return documentos


def _limitar_mensajes(mensajes):
    limitados = []
    for mensaje in mensajes or []:
        if not isinstance(mensaje, dict):
            continue
        normalizado = dict(mensaje)
        contenido = str(normalizado.get('content') or '')
        normalizado['content'] = contenido[:12000]
        limitados.append(normalizado)
    return limitados


class SqlAlchemyHistorialClinicoRepository:
    """Read model that brings published records from the clinical modules together."""

    def __init__(self, db, guias_habilitadas: bool = False):
        self.db = db
        self.guias_habilitadas = guias_habilitadas
        self.consultas = SqlAlchemyConsultaRepository(db)

    async def buscar_guias_clinicas(
        self, pregunta: str, terminos: list[str], contexto: str = ''
    ) -> list[dict]:
        if not self.guias_habilitadas:
            return []
        return await RepositorioGuiasClinicas(self.db).buscar(pregunta, terminos, contexto)

    async def listar_conversaciones(self, paciente_id: int, usuario_id: int) -> list[dict]:
        filas = (await self.db.execute(text('''
            SELECT id, titulo, mensajes, creado_en, actualizado_en
            FROM public.consulta_chat_conversacion
            WHERE paciente_id = :paciente AND usuario_id = :usuario
            ORDER BY actualizado_en DESC, id DESC
        '''), {'paciente': paciente_id, 'usuario': usuario_id})).mappings().all()
        conversaciones = []
        for fila in filas:
            conversacion = dict(fila)
            conversacion['mensajes'] = _limitar_mensajes(conversacion.get('mensajes'))
            conversaciones.append(conversacion)
        return conversaciones

    async def obtener_mensajes_conversacion(self, conversacion_id, paciente_id: int, usuario_id: int):
        fila = (await self.db.execute(text('''
            SELECT mensajes FROM public.consulta_chat_conversacion
            WHERE id = :id AND paciente_id = :paciente AND usuario_id = :usuario
        '''), {'id': conversacion_id, 'paciente': paciente_id, 'usuario': usuario_id})).mappings().one_or_none()
        return _limitar_mensajes(fila['mensajes']) if fila else None

    async def guardar_intercambio(self, conversacion_id, paciente_id: int, usuario_id: int,
                                 pregunta: str, respuesta: dict) -> None:
        mensajes = [{'role': 'user', 'content': pregunta}, {
            'role': 'assistant', 'content': str(respuesta['respuesta'])[:12000],
            'fuentes': respuesta.get('fuentes', []),
            'fuentesGuias': respuesta.get('fuentes_guias', []),
            'consultasAnalizadas': respuesta.get('fuentes_analizadas', 0),
            'consultasRelevantes': respuesta.get('fuentes_relevantes', 0),
            'consultasDisponibles': respuesta.get('fuentes_disponibles', 0),
            'contextoRecortado': respuesta.get('contexto_recortado', False),
        }]
        await self.db.execute(text('''
            INSERT INTO public.consulta_chat_conversacion
                (id, usuario_id, paciente_id, titulo, mensajes)
            VALUES (:id, :usuario, :paciente, :titulo, CAST(:mensajes AS jsonb))
            ON CONFLICT (id) DO UPDATE SET
                mensajes = public.consulta_chat_conversacion.mensajes || EXCLUDED.mensajes,
                actualizado_en = now()
            WHERE public.consulta_chat_conversacion.usuario_id = :usuario
              AND public.consulta_chat_conversacion.paciente_id = :paciente
        '''), {'id': conversacion_id, 'usuario': usuario_id, 'paciente': paciente_id,
               'titulo': pregunta[:38], 'mensajes': json.dumps(mensajes, ensure_ascii=False, default=str)})
        # Detectar un UUID existente que pertenezca a otro médico/paciente.
        guardado = await self.obtener_mensajes_conversacion(conversacion_id, paciente_id, usuario_id)
        if guardado is None:
            raise LookupError('Conversación no encontrada.')

    async def obtener_paciente(self, paciente_id: int):
        return await self.consultas.obtener_paciente(paciente_id)

    async def listar_documentos_historial(self, paciente_id: int) -> list[dict]:
        documentos = await self._datos_relevantes(paciente_id)
        documentos.extend(await self._consultas(paciente_id))
        documentos.extend(await self._resultados_laboratorio(paciente_id))
        documentos.extend(await self._informes_imagen(paciente_id))
        documentos.extend(await self._informes_externos_radiologia(paciente_id))
        documentos.extend(await self._recetas_enfermeria(paciente_id))
        documentos.extend(await self._recetas_farmacia(paciente_id))
        return sorted(documentos, key=lambda item: (str(item['fecha'] or ''), item['tipo'], item['id']), reverse=True)

    async def _datos_relevantes(self, paciente_id: int) -> list[dict]:
        paciente = await self.consultas.obtener_paciente(paciente_id)
        if paciente is None:
            return []

        datos = paciente.get('datos_relevantes_medico') or {}
        lineas = []
        campos = (
            ('enfermedades_cronicas', 'Enfermedades crónicas'),
            ('condiciones_cardiacas', 'Problemas del corazón'),
            ('cirugias', 'Cirugías relevantes'),
            ('organos_faltantes', 'Órgano o parte ausente'),
            ('medicamentos_permanentes', 'Medicamentos permanentes'),
        )
        for clave, etiqueta in campos:
            valores = datos.get(clave) or []
            if valores:
                lineas.append(f"{etiqueta}: {', '.join(str(valor) for valor in valores)}")
        alergias = paciente.get('alergias_medicamentos') or []
        if alergias:
            lineas.append(f"Alergias a medicamentos: {', '.join(str(valor) for valor in alergias)}")
        if datos.get('otros'):
            lineas.append(f"Otros datos clínicos importantes: {datos['otros']}")
        if not lineas:
            return []
        return [{
            'id': paciente_id,
            'tipo': 'dato_relevante',
            'fecha': None,
            'titulo': 'Datos relevantes del paciente',
            'referencia': 'Resumen clínico',
            'motivo': None,
            'contenido': '\n'.join(lineas),
        }]

    async def _consultas(self, paciente_id: int) -> list[dict]:
        filas = await self.consultas.listar_consultas_para_analisis(paciente_id)
        campos = (
            'motivo_consulta', 'diagnostico_principal', 'sintomas', 'enfermedad_actual',
            'antecedentes', 'examen_fisico', 'hallazgos', 'observaciones',
            'evaluacion_clinica', 'diagnosticos_secundarios', 'tratamiento', 'medicamentos',
            'indicaciones', 'estudios_solicitados', 'referencias', 'recomendaciones',
            'plan_seguimiento', 'peso_kg', 'talla_cm', 'temperatura_c',
            'frecuencia_cardiaca', 'frecuencia_respiratoria', 'presion_sistolica',
            'presion_diastolica', 'saturacion_oxigeno',
        )
        return [{
            'id': row['id'],
            'tipo': 'consulta',
            'fecha': row.get('fecha_hora_inicio'),
            'titulo': 'Consulta médica',
            'referencia': f"Consulta #{row['id']}",
            'motivo': row.get('motivo_consulta'),
            'contenido': '\n'.join(
                f'{campo}: {row[campo]}' for campo in campos
                if row.get(campo) is not None and str(row[campo]).strip()
            ),
        } for row in filas]

    async def _resultados_laboratorio(self, paciente_id: int) -> list[dict]:
        filas = (await self.db.execute(text('''
            WITH versiones_publicadas AS (
                SELECT DISTINCT ON (r.estudio_id)
                    r.estudio_id, r.observaciones_generales,
                    v.id AS version_id, v.fecha_hora_publicacion
                FROM public.resultado_laboratorio r
                JOIN public.estudio_solicitado filtro ON filtro.id = r.estudio_id
                    AND filtro.paciente_id = :paciente_id AND filtro.estado = 'publicado'
                JOIN public.servicio servicio_filtro ON servicio_filtro.id = filtro.servicio_id
                    AND servicio_filtro.codigo = 'LAB'
                JOIN public.version_resultado v ON v.resultado_id = r.id
                WHERE v.estado IN ('publicado', 'rectificado')
                ORDER BY r.estudio_id, v.numero_version DESC
            )
            SELECT e.id AS estudio_id, e.referencia, s.id AS solicitud_id, s.fecha_solicitud,
                s.diagnostico_principal, t.nombre AS estudio_nombre,
                v.fecha_hora_publicacion,
                v.observaciones_generales, p.nombre AS parametro,
                p.unidad, p.rango_referencia_texto,
                COALESCE(d.valor_texto, d.valor_cualitativo,
                         d.valor_entero::text, d.valor_decimal::text) AS valor,
                d.fuera_de_rango
            FROM public.estudio_solicitado e
            JOIN public.solicitud s ON s.id = e.solicitud_id
            JOIN public.servicio sv ON sv.id = e.servicio_id AND sv.codigo = 'LAB'
            JOIN public.tipo_estudio t ON t.id = e.tipo_estudio_id
            JOIN versiones_publicadas v ON v.estudio_id = e.id
            LEFT JOIN public.detalle_valor_resultado d ON d.version_resultado_id = v.version_id
            LEFT JOIN public.parametro_plantilla p ON p.id = d.parametro_id
            WHERE e.paciente_id = :paciente_id AND e.estado = 'publicado'
            ORDER BY s.fecha_solicitud DESC, e.id DESC, p.orden
        '''), {'paciente_id': paciente_id})).mappings().all()

        agrupados = {}
        for fila in filas:
            clave = fila['estudio_id']
            documento = agrupados.setdefault(clave, {
                'id': clave, 'tipo': 'laboratorio', 'fecha': fila['fecha_hora_publicacion'] or fila['fecha_solicitud'],
                'titulo': f"Laboratorio · {fila['estudio_nombre']}",
                'referencia': fila['referencia'], 'solicitud_id': fila['solicitud_id'], 'motivo': None,
                'lineas': [f"Estudio: {fila['estudio_nombre']}",
                           f"Fecha de solicitud: {fila['fecha_solicitud']}"] + (
                               [f"Diagnóstico de solicitud: {fila['diagnostico_principal']}"]
                               if fila['diagnostico_principal'] else []
                           ),
                'parametros': set(),
            })
            if fila['observaciones_generales']:
                documento['lineas'].append(f"Observaciones: {fila['observaciones_generales']}")
            if fila['parametro'] and fila['valor'] is not None:
                parametro = (fila['parametro'], fila['valor'])
                if parametro not in documento['parametros']:
                    unidad = f" {fila['unidad']}" if fila['unidad'] else ''
                    rango = f" (referencia: {fila['rango_referencia_texto']})" if fila['rango_referencia_texto'] else ''
                    fuera = ' [marcado fuera del rango de referencia]' if fila['fuera_de_rango'] else ''
                    documento['lineas'].append(f"{fila['parametro']}: {_texto(fila['valor'])}{unidad}{rango}{fuera}")
                    documento['parametros'].add(parametro)

        return _materializar_documentos(agrupados)

    async def _informes_imagen(self, paciente_id: int) -> list[dict]:
        filas = (await self.db.execute(text('''
            SELECT e.id AS estudio_id, e.referencia, s.fecha_solicitud,
                t.nombre AS estudio_nombre, t.codigo AS tipo_estudio_codigo,
                i.numero_version, i.fecha_hora_publicacion,
                i.descripcion_texto, i.datos_ecografia, ri.contenido AS radiologia_contenido,
                ad.texto AS adendas
            FROM public.estudio_solicitado e
            JOIN public.solicitud s ON s.id = e.solicitud_id
            JOIN public.servicio sv ON sv.id = e.servicio_id AND sv.codigo = 'IMG'
            JOIN public.tipo_estudio t ON t.id = e.tipo_estudio_id
            JOIN LATERAL (
                SELECT informe.* FROM public.informe_imagen informe
                WHERE informe.estudio_id = e.id
                    AND informe.estado IN ('publicado', 'rectificado')
                ORDER BY informe.numero_version DESC LIMIT 1
            ) i ON TRUE
            LEFT JOIN public.radiologia_informe ri ON ri.informe_id = i.id
            LEFT JOIN LATERAL (
                SELECT string_agg(a.texto, E'\\n' ORDER BY a.fecha_hora) AS texto
                FROM public.radiologia_adenda a WHERE a.informe_id = i.id
            ) ad ON TRUE
            WHERE e.paciente_id = :paciente_id AND e.estado = 'publicado'
            ORDER BY s.fecha_solicitud DESC, e.id DESC
        '''), {'paciente_id': paciente_id})).mappings().all()
        return [{
            'id': fila['estudio_id'],
            'tipo': 'ecografia' if fila['tipo_estudio_codigo'].upper().startswith('ECO') else 'rayos_x',
            'fecha': fila['fecha_hora_publicacion'] or fila['fecha_solicitud'],
            'titulo': f"{'Ecografía' if fila['tipo_estudio_codigo'].upper().startswith('ECO') else 'Rayos X'} · {fila['estudio_nombre']}",
            'referencia': fila['referencia'], 'motivo': None,
            'contenido': '\n'.join(f'{etiqueta}: {valor}' for etiqueta, valor in (
                ('Estudio', fila['estudio_nombre']),
                ('Fecha de solicitud', fila['fecha_solicitud']),
                ('Informe publicado', fila['descripcion_texto']),
                ('Hallazgos estructurados', _texto(fila['radiologia_contenido']) if fila['radiologia_contenido'] else None),
                ('Datos estructurados de ecografía', _texto(fila['datos_ecografia']) if fila['datos_ecografia'] else None),
                ('Adendas', fila['adendas']),
            ) if valor not in (None, '', {})),
        } for fila in filas]

    async def _informes_externos_radiologia(self, paciente_id: int) -> list[dict]:
        filas = (await self.db.execute(text('''
            SELECT e.id AS estudio_id, e.referencia, s.fecha_solicitud,
                t.nombre AS estudio_nombre, x.id AS informe_id,
                x.establecimiento, x.profesional, x.fecha_informe, x.observaciones
            FROM public.estudio_solicitado e
            JOIN public.solicitud s ON s.id = e.solicitud_id
            JOIN public.servicio sv ON sv.id = e.servicio_id AND sv.codigo = 'IMG'
            JOIN public.tipo_estudio t ON t.id = e.tipo_estudio_id
            JOIN public.radiologia_informe_externo x ON x.estudio_id = e.id AND x.activo
            WHERE e.paciente_id = :paciente_id AND e.estado = 'publicado'
            ORDER BY x.fecha_informe DESC NULLS LAST, x.id DESC
        '''), {'paciente_id': paciente_id})).mappings().all()
        return [{
            'id': fila['informe_id'], 'tipo': 'rayos_x_externo',
            'estudio_id': fila['estudio_id'],
            'fecha': fila['fecha_informe'] or fila['fecha_solicitud'],
            'titulo': f"Informe externo de Rayos X · {fila['estudio_nombre']}",
            'referencia': fila['referencia'], 'motivo': None,
            'contenido': '\n'.join(f'{nombre}: {valor}' for nombre, valor in (
                ('Estudio', fila['estudio_nombre']), ('Establecimiento', fila['establecimiento']),
                ('Profesional', fila['profesional']), ('Observaciones registradas', fila['observaciones']),
                ('Archivo adjunto', 'Existe un archivo externo asociado; el contenido del archivo no se ha extraído.'),
            ) if valor),
        } for fila in filas]

    async def _recetas_enfermeria(self, paciente_id: int) -> list[dict]:
        filas = (await self.db.execute(text('''
            SELECT id, numero_receta, fecha, publicado_en, diagnostico_principal,
                diagnostico_secundario, prescriptor, medicamentos
            FROM public.receta_enfermeria
            WHERE paciente_id = :paciente_id AND estado = 'publicado'
            ORDER BY publicado_en DESC, id DESC
        '''), {'paciente_id': paciente_id})).mappings().all()
        return [{
            'id': fila['id'], 'tipo': 'receta_enfermeria',
            'fecha': fila['publicado_en'] or fila['fecha'],
            'titulo': 'Receta publicada', 'referencia': fila['numero_receta'],
            'motivo': None,
            'contenido': '\n'.join(f'{etiqueta}: {valor}' for etiqueta, valor in (
                ('Número de receta', fila['numero_receta']),
                ('Fecha de emisión', fila['fecha']),
                ('Diagnóstico principal', fila['diagnostico_principal']),
                ('Diagnóstico secundario', fila['diagnostico_secundario']),
                ('Prescriptor', fila['prescriptor']),
                ('Medicamentos registrados', _texto(fila['medicamentos']) if fila['medicamentos'] else None),
            ) if valor not in (None, '', [])),
        } for fila in filas]

    async def _recetas_farmacia(self, paciente_id: int) -> list[dict]:
        filas = (await self.db.execute(text('''
            WITH ultima_version AS (
                SELECT DISTINCT ON (receta_id) id, receta_id, numero_version,
                    estado, fecha_emision
                FROM public.farmacia_receta_version
                WHERE estado <> 'borrador'
                ORDER BY receta_id, numero_version DESC
            )
            SELECT r.id AS receta_id, r.estado AS estado_receta,
                v.id AS version_id, v.numero_version, v.estado AS estado_version,
                COALESCE(v.fecha_emision, r.fecha_emision) AS fecha_emision,
                d.id AS detalle_id, d.nombre_medicamento_snapshot,
                d.presentacion_snapshot, d.concentracion_snapshot,
                d.cantidad_prescrita, d.unidad, d.dosis, d.frecuencia,
                d.duracion, d.via_administracion, d.indicaciones,
                COALESCE((SELECT SUM(ed.cantidad_entregada)
                    FROM public.farmacia_entrega_detalle ed
                    JOIN public.farmacia_entrega ent ON ent.id = ed.entrega_id
                    WHERE ed.receta_detalle_id = d.id AND ent.receta_version_id = v.id), 0) AS cantidad_entregada
            FROM public.farmacia_receta r
            JOIN ultima_version v ON v.receta_id = r.id
            LEFT JOIN public.farmacia_receta_detalle d ON d.receta_version_id = v.id
            WHERE r.paciente_id = :paciente_id
            ORDER BY fecha_emision DESC, r.id DESC, d.id
        '''), {'paciente_id': paciente_id})).mappings().all()
        agrupados = {}
        for fila in filas:
            clave = fila['receta_id']
            documento = agrupados.setdefault(clave, {
                'id': clave, 'tipo': 'receta_farmacia', 'fecha': fila['fecha_emision'],
                'titulo': 'Receta de farmacia', 'referencia': f"Receta #{clave}", 'motivo': None,
                'lineas': [f"Estado de receta: {fila['estado_receta']}",
                           f"Estado de versión {fila['numero_version']}: {fila['estado_version']}"],
            })
            if fila['detalle_id'] is not None:
                texto = f"Medicamento: {fila['nombre_medicamento_snapshot']}"
                especificaciones = (
                    ('Presentación', fila['presentacion_snapshot']), ('Concentración', fila['concentracion_snapshot']),
                    ('Cantidad prescrita', f"{fila['cantidad_prescrita']} {fila['unidad']}"),
                    ('Cantidad dispensada', f"{fila['cantidad_entregada']} {fila['unidad']}"),
                    ('Dosis', fila['dosis']), ('Frecuencia', fila['frecuencia']),
                    ('Duración', fila['duracion']), ('Vía', fila['via_administracion']),
                    ('Indicaciones', fila['indicaciones']),
                )
                documento['lineas'].append(texto)
                documento['lineas'].extend(f'{nombre}: {valor}' for nombre, valor in especificaciones if valor)
        return _materializar_documentos(agrupados)
