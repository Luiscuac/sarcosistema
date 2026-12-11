"""Persistencia de conversaciones del analizador clínico."""
from alembic import op


revision = '20261211_0024'
down_revision = '20261207_0023'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''CREATE TABLE public.consulta_chat_conversacion (
        id uuid PRIMARY KEY,
        usuario_id bigint NOT NULL REFERENCES public.usuario(id) ON DELETE CASCADE,
        paciente_id bigint NOT NULL REFERENCES public.paciente(id) ON DELETE CASCADE,
        titulo text NOT NULL DEFAULT 'Nueva conversación',
        mensajes jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(mensajes) = 'array'),
        creado_en timestamptz NOT NULL DEFAULT now(),
        actualizado_en timestamptz NOT NULL DEFAULT now(),
        UNIQUE (id, usuario_id, paciente_id)
    )''')
    op.execute('CREATE INDEX ix_consulta_chat_usuario_paciente_fecha ON public.consulta_chat_conversacion (usuario_id, paciente_id, actualizado_en DESC)')
    op.execute("COMMENT ON TABLE public.consulta_chat_conversacion IS 'Conversaciones del analizador local del historial clínico, aisladas por médico y paciente.'")


def downgrade():
    op.execute('DROP TABLE public.consulta_chat_conversacion')
