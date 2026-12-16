"""Estimaciones de edad ósea y revisiones médicas independientes del informe."""
from alembic import op

revision = '20261215_0023'
down_revision = '20261121_0022'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''CREATE TABLE public.edad_osea_analisis (
        id uuid PRIMARY KEY,
        estudio_id bigint NOT NULL REFERENCES public.estudio_solicitado(id),
        archivo_id bigint NOT NULL REFERENCES public.archivo_imagen(id),
        solicitado_por bigint NOT NULL REFERENCES public.usuario(id),
        clave uuid NOT NULL,
        entrada jsonb NOT NULL,
        huella_entrada text NOT NULL CHECK (huella_entrada ~ '^[0-9a-f]{64}$'),
        edad_osea_meses integer NOT NULL CHECK (edad_osea_meses BETWEEN 0 AND 239),
        edad_cronologica_meses integer NOT NULL CHECK (edad_cronologica_meses BETWEEN 0 AND 215),
        modelo text NOT NULL,
        creado_en timestamptz NOT NULL DEFAULT now(),
        UNIQUE(solicitado_por, clave)
    )''')
    op.execute('CREATE INDEX ix_edad_osea_estudio ON public.edad_osea_analisis(estudio_id, solicitado_por, creado_en DESC)')
    op.execute('''CREATE TABLE public.edad_osea_revision (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        analisis_id uuid NOT NULL REFERENCES public.edad_osea_analisis(id),
        usuario_id bigint NOT NULL REFERENCES public.usuario(id),
        version integer NOT NULL CHECK (version > 0),
        decision text NOT NULL CHECK (decision IN ('aceptada_como_propuesta','corregida','rechazada')),
        motivo text NOT NULL CHECK (length(motivo) <= 2000),
        edad_corregida_meses integer CHECK (edad_corregida_meses BETWEEN 0 AND 239),
        fecha timestamptz NOT NULL DEFAULT now(),
        UNIQUE(analisis_id, version),
        CHECK (decision = 'aceptada_como_propuesta' OR length(trim(motivo)) > 0),
        CHECK ((decision = 'corregida') = (edad_corregida_meses IS NOT NULL))
    )''')
    op.execute('''CREATE FUNCTION public.proteger_historial_edad_osea() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'Las estimaciones y revisiones de edad ósea son históricas'; END $$''')
    for tabla in ('edad_osea_analisis', 'edad_osea_revision'):
        op.execute(f'CREATE TRIGGER trg_{tabla}_historica BEFORE UPDATE OR DELETE ON public.{tabla} '
                   'FOR EACH ROW EXECUTE FUNCTION public.proteger_historial_edad_osea()')


def downgrade():
    raise RuntimeError('No eliminar automáticamente el historial de estimación y revisión médica.')
