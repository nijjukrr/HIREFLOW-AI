from sqlalchemy import Connection, inspect, text

LEGACY_REVISION_ALIASES = {
    "0003_foundation_constraint_alignment": "0003_constraint_alignment",
}


def normalize_legacy_revisions(connection: Connection) -> None:
    """Map released legacy revision IDs before Alembic resolves the current revision."""
    if not inspect(connection).has_table("alembic_version"):
        connection.commit()
        return

    for legacy_revision, current_revision in LEGACY_REVISION_ALIASES.items():
        connection.execute(
            text(
                "UPDATE alembic_version SET version_num = :current_revision "
                "WHERE version_num = :legacy_revision"
            ),
            {
                "current_revision": current_revision,
                "legacy_revision": legacy_revision,
            },
        )
    connection.commit()
