"""Registra alergias a medicamentos por paciente."""
from alembic import op

revision = '20261216_0023'
down_revision = '20261121_0022'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('ALTER TABLE public.paciente ADD COLUMN alergias_medicamentos text[]')


def downgrade():
    raise RuntimeError('No eliminar automáticamente las alergias registradas.')
