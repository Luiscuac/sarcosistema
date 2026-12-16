"""Une las ramas independientes creadas después de 20261121_0022."""
from alembic import op


revision = '20261217_0026'
down_revision = ('20261214_0025', '20261215_0023', '20261216_0023')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    raise RuntimeError('Revertir el merge exige decidir qué ramas conservar.')
