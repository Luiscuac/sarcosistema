"""Copias inmutables y enlaces permanentes QR por informe."""
from alembic import op


revision = '20261207_0023'
down_revision = '20261121_0022'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''CREATE TABLE IF NOT EXISTS public.informe_enlace_permanente (
        id uuid PRIMARY KEY,
        tipo text NOT NULL CHECK (tipo IN ('consulta','laboratorio','ecografia','receta')),
        referencia_id bigint NOT NULL,
        version_clave text NOT NULL,
        copia_informe jsonb NOT NULL,
        usuario_creacion_id bigint REFERENCES public.usuario(id) ON DELETE SET NULL,
        creado_en timestamptz NOT NULL DEFAULT now(),
        CONSTRAINT uq_informe_enlace_version UNIQUE (tipo, referencia_id, version_clave)
    )''')
    op.execute("COMMENT ON TABLE public.informe_enlace_permanente IS 'Copias de informes publicadas mediante QR permanente; se eliminan al borrar el informe de origen.'")
    op.execute('''CREATE OR REPLACE FUNCTION public.invalidar_enlaces_qr_informe()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_ARGV[0] = 'ecografia' THEN
                DELETE FROM public.informe_enlace_permanente
                WHERE tipo = 'ecografia' AND version_clave = OLD.id::text;
            ELSE
                DELETE FROM public.informe_enlace_permanente
                WHERE tipo = TG_ARGV[0] AND referencia_id = OLD.id;
            END IF;
            RETURN OLD;
        END;
        $$''')
    for tabla, tipo in (
        ('consulta', 'consulta'), ('solicitud', 'laboratorio'),
        ('informe_imagen', 'ecografia'), ('receta_enfermeria', 'receta'),
    ):
        op.execute(f'DROP TRIGGER IF EXISTS trg_invalidar_enlace_qr_{tipo} ON public.{tabla}')
        op.execute(f'''CREATE TRIGGER trg_invalidar_enlace_qr_{tipo}
            AFTER DELETE ON public.{tabla} FOR EACH ROW
            EXECUTE FUNCTION public.invalidar_enlaces_qr_informe('{tipo}')''')


def downgrade():
    raise RuntimeError('No invalidar ni borrar enlaces QR permanentes registrados.')
