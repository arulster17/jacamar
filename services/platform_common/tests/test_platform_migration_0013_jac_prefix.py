"""Migration 0013 (`jac_sk_` key tag; docs/phase1-contracts.md §3 and §5, docs/PLAN.md,
Decisions, "The Jacamar rename, option A (2026-12-20)"): on a database at 0012 that holds
`loom_sk_` keys, it revokes every live one and keeps the rows; afterwards the database
accepts a new key only with a `jac_sk_` prefix, refuses a live `loom_sk_` row, and still
lets an old revoked row be updated.

One database per module, next to the session's, migrated to 0012, given old rows, then
migrated to 0013 (the pattern of test_platform_migration_0010.py); each test changes it
only inside a transaction it rolls back."""

from __future__ import annotations

import datetime as dt
import secrets
import uuid
from collections.abc import Iterator

import psycopg
import pytest
from psycopg import errors, sql

from loom_platform import migrate
from loom_platform.apikeys import PREFIX_LEN, generate_api_key
from loom_platform.migrate import load_migrations, upgrade

pytestmark = pytest.mark.postgres

EARLIER = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)


def _old_prefix() -> str:
    return "loom_sk_" + secrets.token_hex(6)  # 12 hex characters: base62


def _insert_key(
    conn: psycopg.Connection,
    org: uuid.UUID,
    prefix: str,
    *,
    revoked_at: dt.datetime | None = None,
    scopes: list[str] | None = None,
) -> uuid.UUID:
    row = conn.execute(
        "INSERT INTO api_keys (org_id, name, prefix, key_hash, scopes, revoked_at) "
        "VALUES (%s, 'test', %s, %s, %s::text[], %s) RETURNING id",
        (org, prefix, secrets.token_bytes(32), scopes or [], revoked_at),
    ).fetchone()
    assert row is not None
    return row[0]


@pytest.fixture(scope="module")
def migrated(pg_url: str) -> Iterator[tuple[str, dict[str, uuid.UUID], uuid.UUID]]:
    """(database url, old key ids by kind, org id), the database migrated to 0013 after
    old `loom_sk_` keys were written at 0012."""
    every = load_migrations()
    assert [m.version for m in every][:12] == list(range(1, 13))
    name = f"loom_m0013_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(pg_url, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    info = psycopg.conninfo.conninfo_to_dict(pg_url)
    url = psycopg.conninfo.make_conninfo("", **{**info, "dbname": name})
    try:
        with pytest.MonkeyPatch.context() as m:
            m.setattr(migrate, "load_migrations", lambda: every[:12])
            assert [mig.version for mig in upgrade(url)] == list(range(1, 13))
        with psycopg.connect(url) as conn:
            org = conn.execute(
                "INSERT INTO orgs (name, status) VALUES ('before 0013', 'active') RETURNING id"
            ).fetchone()[0]  # type: ignore[index]
            ids = {
                "live": _insert_key(conn, org, _old_prefix()),
                "revoked": _insert_key(conn, org, _old_prefix(), revoked_at=EARLIER),
                "playground": _insert_key(conn, org, _old_prefix(), scopes=["playground"]),
            }
            conn.commit()
        done = [mig.version for mig in upgrade(url)]
        assert done[:1] == [13]
        assert done == [m.version for m in every if m.version >= 13]
        yield url, ids, org
    finally:
        with psycopg.connect(pg_url, autocommit=True) as conn:
            conn.execute(
                sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name))
            )


def test_0013_is_the_jac_key_prefix_migration() -> None:
    by_version = {m.version: m for m in load_migrations()}
    assert by_version[13].name == "jac_key_prefix"


def test_old_live_rows_are_revoked_and_kept(migrated) -> None:
    url, ids, _ = migrated
    with psycopg.connect(url) as conn:
        rows = dict(
            conn.execute(
                "SELECT id, revoked_at FROM api_keys WHERE id = ANY(%s)", (list(ids.values()),)
            ).fetchall()
        )
        live_loom = conn.execute(
            "SELECT count(*) FROM api_keys WHERE prefix ~ '^loom_sk_' AND revoked_at IS NULL"
        ).fetchone()
    assert set(rows) == set(ids.values())  # no row deleted
    assert rows[ids["live"]] is not None
    assert rows[ids["playground"]] is not None
    assert rows[ids["revoked"]] == EARLIER  # an earlier revoke keeps its own time
    assert live_loom == (0,)


def test_old_check_is_replaced(migrated) -> None:
    url, _, _ = migrated
    with psycopg.connect(url) as conn:
        names = {
            r[0]
            for r in conn.execute(
                "SELECT conname FROM pg_constraint "
                "WHERE conrelid = 'api_keys'::regclass AND contype = 'c'"
            ).fetchall()
        }
    assert "api_keys_prefix_check" not in names
    assert "api_keys_prefix_jac_check" in names


def test_a_new_jac_key_is_accepted(migrated) -> None:
    url, _, org = migrated
    key = generate_api_key()
    assert len(key.prefix) == PREFIX_LEN == 19
    with psycopg.connect(url) as conn:
        try:
            kid = _insert_key(conn, org, key.prefix)
            conn.execute("UPDATE api_keys SET rpm_limit = 5 WHERE id = %s", (kid,))
            conn.execute("UPDATE api_keys SET revoked_at = now() WHERE id = %s", (kid,))
        finally:
            conn.rollback()


@pytest.mark.parametrize(
    ("prefix", "revoked"),
    [
        # Fixed values (not _old_prefix()): xdist workers must collect the same test ids.
        pytest.param("loom_sk_" + "A" * 12, False, id="old-tag-live"),
        # A new loom_sk_ row, even one written as revoked.
        pytest.param("loom_sk_" + "B" * 12, True, id="old-tag-revoked"),
        pytest.param("jac_sk_" + "a" * 11, False, id="11-lookup-chars"),
        pytest.param("jac_sk_" + "a" * 13, False, id="13-lookup-chars"),
        pytest.param("jac_sk_" + "a" * 11 + "!", False, id="not-base62"),
        pytest.param("jac_sk" + "a" * 13, False, id="no-tag-separator"),
    ],
)
def test_a_new_row_must_be_jac(migrated, prefix: str, revoked: bool) -> None:
    url, _, org = migrated
    with psycopg.connect(url) as conn:
        try:
            with pytest.raises(errors.CheckViolation):
                _insert_key(conn, org, prefix, revoked_at=EARLIER if revoked else None)
        finally:
            conn.rollback()


def test_an_old_revoked_row_can_still_be_updated(migrated) -> None:
    """The later UPDATEs of an old row: the web app's revoke (by id, also of a row already
    revoked), the playground's expiry and sign-out revokes, the M1 driver's limit update,
    and an UPDATE that names the prefix without changing it."""
    url, ids, _ = migrated
    with psycopg.connect(url) as conn:
        try:
            for kid in ids.values():
                n = conn.execute(
                    "UPDATE api_keys SET revoked_at = now() WHERE id = %s", (kid,)
                ).rowcount
                assert n == 1
                n = conn.execute(
                    "UPDATE api_keys SET rpm_limit = 7, tpm_limit = 700, concurrency_limit = 2 "
                    "WHERE id = %s",
                    (kid,),
                ).rowcount
                assert n == 1
                n = conn.execute(
                    "UPDATE api_keys SET prefix = prefix, name = 'renamed' WHERE id = %s", (kid,)
                ).rowcount
                assert n == 1
        finally:
            conn.rollback()


def test_an_old_row_cannot_be_made_live(migrated) -> None:
    url, ids, _ = migrated
    with psycopg.connect(url) as conn:
        try:
            for kid in ids.values():
                with pytest.raises(errors.CheckViolation), conn.transaction():
                    conn.execute("UPDATE api_keys SET revoked_at = NULL WHERE id = %s", (kid,))
        finally:
            conn.rollback()


def test_a_jac_row_cannot_take_an_old_prefix(migrated) -> None:
    url, _, org = migrated
    with psycopg.connect(url) as conn:
        try:
            kid = _insert_key(conn, org, generate_api_key().prefix)
            for revoked_at in (None, EARLIER):
                with pytest.raises(errors.CheckViolation), conn.transaction():
                    conn.execute(
                        "UPDATE api_keys SET prefix = %s, revoked_at = %s WHERE id = %s",
                        (_old_prefix(), revoked_at, kid),
                    )
        finally:
            conn.rollback()
