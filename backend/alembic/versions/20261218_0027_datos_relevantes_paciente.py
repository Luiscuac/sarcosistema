"""Datos clínicos generales de atención registrados para el médico."""
from alembic import op


revision = '20261218_0027'
down_revision = '20261217_0026'
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE public.paciente
        ADD COLUMN datos_relevantes_medico jsonb NOT NULL DEFAULT '{}'::jsonb
    """)
    op.execute("""
        ALTER TABLE public.paciente
        ADD CONSTRAINT ck_paciente_datos_relevantes_objeto
        CHECK (jsonb_typeof(datos_relevantes_medico) = 'object')
    """)


def downgrade():
    raise RuntimeError('No eliminar automáticamente los datos relevantes del paciente.')
