"""Shared database setup helpers for import tests."""


def install_supabase_auth_helpers(conn):
    conn.execute(
        """
        create schema if not exists auth;

        create or replace function auth.jwt() returns jsonb
        language sql stable as $$
          select coalesce(nullif(current_setting('request.jwt.claims', true), '')::jsonb, '{}'::jsonb)
        $$;

        create or replace function auth.uid() returns uuid
        language sql stable as $$
          select nullif(
            coalesce(
              current_setting('request.jwt.claim.sub', true),
              nullif(current_setting('request.jwt.claims', true), '')::jsonb ->> 'sub'
            ),
            ''
          )::uuid
        $$;
        """
    )
