"""Biblioteca local de guías clínicas para consultas (RAG extractivo)."""
from alembic import op


revision = '20261214_0025'
down_revision = '20261211_0024'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('''CREATE TABLE public.consulta_guia_documento (
        id text PRIMARY KEY,
        fuente_id text NOT NULL,
        titulo text NOT NULL,
        fuente_url text NOT NULL,
        licencia text NOT NULL,
        version text NOT NULL,
        archivo text NOT NULL,
        sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
        contenido text NOT NULL CHECK (length(contenido) > 0),
        activo boolean NOT NULL DEFAULT true,
        creado_en timestamptz NOT NULL DEFAULT now(),
        UNIQUE (fuente_id, sha256)
    )''')
    op.execute('''CREATE TABLE public.consulta_guia_fragmento (
        id text PRIMARY KEY,
        documento_id text NOT NULL REFERENCES public.consulta_guia_documento(id) ON DELETE RESTRICT,
        pagina integer NOT NULL CHECK (pagina > 0),
        orden integer NOT NULL CHECK (orden > 0),
        texto text NOT NULL CHECK (length(texto) > 0),
        busqueda_es tsvector GENERATED ALWAYS AS (to_tsvector('spanish', texto)) STORED,
        busqueda_en tsvector GENERATED ALWAYS AS (to_tsvector('english', texto)) STORED,
        UNIQUE (documento_id, pagina, orden)
    )''')
    op.execute('CREATE INDEX ix_consulta_guia_fragmento_es ON public.consulta_guia_fragmento USING gin (busqueda_es)')
    op.execute('CREATE INDEX ix_consulta_guia_fragmento_en ON public.consulta_guia_fragmento USING gin (busqueda_en)')
    op.execute('CREATE INDEX ix_consulta_guia_activo ON public.consulta_guia_documento (activo, fuente_id)')
    op.execute("COMMENT ON TABLE public.consulta_guia_documento IS 'Versiones inmutables de guías locales, separadas de datos de pacientes.'")


def downgrade():
    op.execute('DROP TABLE public.consulta_guia_fragmento')
    op.execute('DROP TABLE public.consulta_guia_documento')
