"""Persistencia local de documentos guía; no contiene datos de pacientes."""
import re
import unicodedata

from sqlalchemy import text


class RepositorioGuiasClinicas:
    def __init__(self, db):
        self.db = db

    async def indexar(self, documento: dict, fragmentos: list[dict]) -> None:
        existente = (await self.db.execute(text('''
            SELECT sha256, contenido FROM public.consulta_guia_documento
            WHERE id = :id FOR UPDATE
        '''), {'id': documento['id']})).mappings().one_or_none()
        if existente and (existente['sha256'] != documento['sha256']
                          or existente['contenido'] != documento['contenido']):
            raise ValueError('La versión de guía existente no coincide; no se sobrescribió.')

        await self.db.execute(text('''
            UPDATE public.consulta_guia_documento SET activo = false
            WHERE fuente_id = :fuente_id AND id <> :id
        '''), {'fuente_id': documento['fuente_id'], 'id': documento['id']})
        await self.db.execute(text('''
            INSERT INTO public.consulta_guia_documento
                (id,fuente_id,titulo,fuente_url,licencia,version,archivo,sha256,contenido)
            VALUES (:id,:fuente_id,:titulo,:fuente_url,:licencia,:version,:archivo,:sha256,:contenido)
            ON CONFLICT (id) DO NOTHING
        '''), documento)

        for fragmento in fragmentos:
            await self.db.execute(text('''
                INSERT INTO public.consulta_guia_fragmento
                    (id,documento_id,pagina,orden,texto)
                VALUES (:id,:documento_id,:pagina,:orden,:texto)
                ON CONFLICT (id) DO NOTHING
            '''), {**fragmento, 'documento_id': documento['id']})

    async def desactivar(self, fuente_id: str) -> None:
        await self.db.execute(text('''
            UPDATE public.consulta_guia_documento SET activo = false
            WHERE fuente_id = :fuente_id
        '''), {'fuente_id': fuente_id})

    async def buscar(
        self, pregunta: str, terminos: list[str], contexto: str = '', limite: int = 5
    ) -> list[dict]:
        consulta = _crear_consulta(pregunta, terminos, contexto)
        if not consulta:
            return []
        filas = (await self.db.execute(text('''
            WITH consulta AS (
                SELECT to_tsquery('spanish', :texto) AS es,
                       to_tsquery('english', :texto) AS en
            )
            SELECT d.id AS documento_id, d.titulo, d.fuente_url, d.licencia,
                d.version, d.sha256, f.id AS fragmento_id, f.pagina, f.texto,
                ts_rank_cd(f.busqueda_es, consulta.es)
                    + ts_rank_cd(f.busqueda_en, consulta.en) AS relevancia
            FROM public.consulta_guia_fragmento f
            JOIN public.consulta_guia_documento d ON d.id = f.documento_id
            CROSS JOIN consulta
            WHERE d.activo
                AND (f.busqueda_es @@ consulta.es OR f.busqueda_en @@ consulta.en)
            ORDER BY relevancia DESC, d.id, f.pagina, f.orden
            LIMIT :limite
        '''), {'texto': consulta, 'limite': limite})).mappings().all()
        return [dict(fila) for fila in filas]


def _crear_consulta(pregunta: str, terminos: list[str], contexto: str = '') -> str:
    tokens = []
    sinonimos = {
        'hemoglobina': ('hemoglobin', 'haemoglobin'),
        'hemoglobina glicosilada': ('glycated hemoglobin', 'glycated haemoglobin'),
        'anemia': ('anaemia',),
        'presion arterial': ('blood pressure',),
        'tension arterial': ('blood pressure',),
        'seguimiento': ('follow up', 'follow-up', 'monitoring'),
        'tratamiento farmacologico': ('pharmacological treatment', 'drug therapy'),
        'adultos': ('adults',),
    }
    entradas = []
    for texto in [*terminos[:12], pregunta]:
        normalizado = ''.join(
            caracter for caracter in unicodedata.normalize('NFKD', texto.casefold())
            if not unicodedata.combining(caracter)
        )
        for termino, equivalentes in sinonimos.items():
            if termino in normalizado:
                entradas.extend(equivalentes)
        entradas.append(texto)
    entradas.append(contexto)
    for texto in entradas:
        for token in re.findall(r"[\wÀ-ÿ]{2,}", texto.casefold(), flags=re.UNICODE):
            if token not in tokens:
                tokens.append(token)
            if len(tokens) >= 48:
                break
        if len(tokens) >= 48:
            break
    return ' | '.join(f'{token}:*' for token in tokens)
