"""titles genres labels ratings

Revision ID: 1db4b560d5a9
Revises: 53822395b7ab
Create Date: 2026-12-11 14:20:18.647674

"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "1db4b560d5a9"
down_revision: str | Sequence[str] | None = "53822395b7ab"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The fixed genre list: TMDB's movie and TV genres (the union by TMDB ID) with their
# English and Russian names. Russian names are written as escapes: the repository keeps
# Cyrillic out of code. IDs are fixed (UUID5 of the TMDB ID), so demo data and later
# migrations can refer to them.
GENRES = [
    (
        12,
        "b3c4f2ae-68b0-5e13-88c1-92700471bb82",
        "Adventure",
        "\u041f\u0440\u0438\u043a\u043b\u044e\u0447\u0435\u043d\u0438\u044f",
    ),
    (
        14,
        "4676c95f-5446-58ec-8b97-66ac1a70f987",
        "Fantasy",
        "\u0424\u044d\u043d\u0442\u0435\u0437\u0438",
    ),
    (
        16,
        "60222211-c698-57e4-969d-0e6bc6ead3bc",
        "Animation",
        "\u041c\u0443\u043b\u044c\u0442\u0444\u0438\u043b\u044c\u043c",
    ),
    (18, "1f1db394-5e3a-5696-bd63-372a06290e39", "Drama", "\u0414\u0440\u0430\u043c\u0430"),
    (27, "55755c5a-67be-5158-9c2a-7b13335a29ea", "Horror", "\u0423\u0436\u0430\u0441\u044b"),
    (28, "acd6140c-efa5-5c71-a55c-2f2d5fc5b91f", "Action", "\u0411\u043e\u0435\u0432\u0438\u043a"),
    (
        35,
        "65a9169a-daf1-57cf-8be0-5607de2ca77a",
        "Comedy",
        "\u041a\u043e\u043c\u0435\u0434\u0438\u044f",
    ),
    (
        36,
        "221e3ad0-3a66-5365-a273-06a13edc3b16",
        "History",
        "\u0418\u0441\u0442\u043e\u0440\u0438\u044f",
    ),
    (
        37,
        "39b4174d-21e0-5d9e-88bd-c401045af187",
        "Western",
        "\u0412\u0435\u0441\u0442\u0435\u0440\u043d",
    ),
    (
        53,
        "b3924d53-329c-5139-8373-f6f2d8b2480f",
        "Thriller",
        "\u0422\u0440\u0438\u043b\u043b\u0435\u0440",
    ),
    (
        80,
        "b44900de-6aae-5f1b-af14-4bf85df93090",
        "Crime",
        "\u041a\u0440\u0438\u043c\u0438\u043d\u0430\u043b",
    ),
    (
        99,
        "daa9d9ff-dda9-5390-a32a-cffd41daa7c8",
        "Documentary",
        "\u0414\u043e\u043a\u0443\u043c\u0435\u043d\u0442\u0430\u043b\u044c\u043d\u044b\u0439",
    ),
    (
        878,
        "a9777abf-77d3-59c6-a998-df11b1cbcfbe",
        "Science Fiction",
        "\u0424\u0430\u043d\u0442\u0430\u0441\u0442\u0438\u043a\u0430",
    ),
    (
        9648,
        "3bd23b0e-5ebd-5654-a327-48e7da2e7fc2",
        "Mystery",
        "\u0414\u0435\u0442\u0435\u043a\u0442\u0438\u0432",
    ),
    (
        10402,
        "c0fe2b27-686f-5e7a-b245-f54dff6bb007",
        "Music",
        "\u041c\u0443\u0437\u044b\u043a\u0430",
    ),
    (
        10749,
        "e17c2f8c-e380-5c90-8fd1-c500729311a3",
        "Romance",
        "\u041c\u0435\u043b\u043e\u0434\u0440\u0430\u043c\u0430",
    ),
    (
        10751,
        "f9b62847-5360-5893-9835-65c4025d7938",
        "Family",
        "\u0421\u0435\u043c\u0435\u0439\u043d\u044b\u0439",
    ),
    (
        10752,
        "ec6ecf3b-7091-5c12-a2fa-0ea7076e212b",
        "War",
        "\u0412\u043e\u0435\u043d\u043d\u044b\u0439",
    ),
    (
        10759,
        "81ea74ec-5cbd-5989-a467-944aed82d7bc",
        "Action & Adventure",
        "\u0411\u043e\u0435\u0432\u0438\u043a \u0438 \u043f\u0440\u0438\u043a\u043b\u044e\u0447\u0435\u043d\u0438\u044f",  # noqa: E501 (an escaped Russian name)
    ),
    (
        10762,
        "8cda7013-1d1a-5293-86d6-13abddc5b0ec",
        "Kids",
        "\u0414\u0435\u0442\u0441\u043a\u0438\u0439",
    ),
    (
        10763,
        "bac562d8-1ae5-5fe5-83c1-5e06fe2dae27",
        "News",
        "\u041d\u043e\u0432\u043e\u0441\u0442\u0438",
    ),
    (
        10764,
        "7c0b75e3-932c-58e9-bbde-23460cdfe928",
        "Reality",
        "\u0420\u0435\u0430\u043b\u0438\u0442\u0438-\u0448\u043e\u0443",
    ),
    (
        10765,
        "5af112d2-821f-59a3-a10d-6db18cfb68e7",
        "Sci-Fi & Fantasy",
        "\u041d\u0424 \u0438 \u0444\u044d\u043d\u0442\u0435\u0437\u0438",
    ),
    (
        10766,
        "df082f36-a8b9-585f-8ee8-c7592df2181d",
        "Soap",
        "\u041c\u044b\u043b\u044c\u043d\u0430\u044f \u043e\u043f\u0435\u0440\u0430",
    ),
    (
        10767,
        "277bb46a-aaa6-5b5c-bdbe-d7304d35f80b",
        "Talk",
        "\u0422\u043e\u043a-\u0448\u043e\u0443",
    ),
    (
        10768,
        "cc8b2dbf-3aef-59b9-ba5c-b352a3cc6e42",
        "War & Politics",
        "\u0412\u043e\u0439\u043d\u0430 \u0438 \u043f\u043e\u043b\u0438\u0442\u0438\u043a\u0430",
    ),
    (
        10770,
        "4756c9f4-4cc8-5511-aee1-2a3e45b82600",
        "TV Movie",
        "\u0422\u0435\u043b\u0435\u0432\u0438\u0437\u0438\u043e\u043d\u043d\u044b\u0439 \u0444\u0438\u043b\u044c\u043c",  # noqa: E501 (an escaped Russian name)
    ),
]


def upgrade() -> None:
    """Upgrade schema."""
    # ### commands auto generated by Alembic - please adjust! ###
    op.create_table(
        "genres",
        sa.Column("tmdb_id", sa.Integer(), nullable=False),
        sa.Column("name_en", sa.String(length=50), nullable=False),
        sa.Column("name_ru", sa.String(length=50), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_genres")),
        sa.UniqueConstraint("tmdb_id", name=op.f("uq_genres_tmdb_id")),
    )
    op.create_table(
        "titles",
        sa.Column("watchlist_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("original_title", sa.String(length=300), nullable=True),
        sa.Column(
            "kind",
            sa.Enum(
                "movie",
                "series",
                "cartoon",
                "animated_series",
                "anime",
                name="title_kind",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "want",
                "now",
                "pause",
                "done",
                name="title_status",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "tmdb_type",
            sa.Enum(
                "movie", "tv", name="tmdb_media_type", native_enum=False, create_constraint=True
            ),
            nullable=True,
        ),
        sa.Column("tmdb_id", sa.Integer(), nullable=True),
        sa.Column("poster_path", sa.String(length=200), nullable=True),
        sa.Column("note", sa.String(length=2000), nullable=True),
        sa.Column("watched_on", sa.Date(), nullable=True),
        sa.Column("season", sa.Integer(), nullable=True),
        sa.Column("episode", sa.Integer(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(tmdb_id IS NULL) = (tmdb_type IS NULL)", name=op.f("ck_titles_tmdb_id_with_type")
        ),
        sa.CheckConstraint("episode >= 1", name=op.f("ck_titles_episode_positive")),
        sa.CheckConstraint("season >= 1", name=op.f("ck_titles_season_positive")),
        sa.CheckConstraint("year BETWEEN 1870 AND 2200", name=op.f("ck_titles_year_range")),
        sa.ForeignKeyConstraint(
            ["watchlist_id"],
            ["watchlists.id"],
            name=op.f("fk_titles_watchlist_id_watchlists"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_titles")),
        sa.UniqueConstraint(
            "watchlist_id",
            "tmdb_type",
            "tmdb_id",
            name=op.f("uq_titles_watchlist_id_tmdb_type_tmdb_id"),
        ),
    )
    with op.batch_alter_table("titles", schema=None) as batch_op:
        batch_op.create_index(
            "ix_titles_watchlist_id_status", ["watchlist_id", "status"], unique=False
        )

    op.create_table(
        "watchlist_labels",
        sa.Column("watchlist_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("color", sa.String(length=20), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["watchlist_id"],
            ["watchlists.id"],
            name=op.f("fk_watchlist_labels_watchlist_id_watchlists"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_watchlist_labels")),
        sa.UniqueConstraint(
            "watchlist_id", "name", name=op.f("uq_watchlist_labels_watchlist_id_name")
        ),
    )
    op.create_table(
        "title_genres",
        sa.Column("title_id", sa.Uuid(), nullable=False),
        sa.Column("genre_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["genre_id"],
            ["genres.id"],
            name=op.f("fk_title_genres_genre_id_genres"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["title_id"],
            ["titles.id"],
            name=op.f("fk_title_genres_title_id_titles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("title_id", "genre_id", name=op.f("pk_title_genres")),
    )
    with op.batch_alter_table("title_genres", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_title_genres_genre_id"), ["genre_id"], unique=False)

    op.create_table(
        "title_labels",
        sa.Column("title_id", sa.Uuid(), nullable=False),
        sa.Column("label_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["label_id"],
            ["watchlist_labels.id"],
            name=op.f("fk_title_labels_label_id_watchlist_labels"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["title_id"],
            ["titles.id"],
            name=op.f("fk_title_labels_title_id_titles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("title_id", "label_id", name=op.f("pk_title_labels")),
    )
    with op.batch_alter_table("title_labels", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_title_labels_label_id"), ["label_id"], unique=False)

    op.create_table(
        "title_ratings",
        sa.Column("title_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("rating BETWEEN 1 AND 10", name=op.f("ck_title_ratings_rating_range")),
        sa.ForeignKeyConstraint(
            ["title_id"],
            ["titles.id"],
            name=op.f("fk_title_ratings_title_id_titles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_title_ratings_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("title_id", "user_id", name=op.f("pk_title_ratings")),
    )
    with op.batch_alter_table("title_ratings", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_title_ratings_user_id"), ["user_id"], unique=False)

    # ### end Alembic commands ###
    genres = sa.table(
        "genres",
        sa.column("id", sa.Uuid()),
        sa.column("tmdb_id", sa.Integer()),
        sa.column("name_en", sa.String()),
        sa.column("name_ru", sa.String()),
    )
    op.bulk_insert(
        genres,
        [
            {"id": uuid.UUID(id_), "tmdb_id": tmdb_id, "name_en": name_en, "name_ru": name_ru}
            for tmdb_id, id_, name_en, name_ru in GENRES
        ],
    )


def downgrade() -> None:
    """Downgrade schema."""
    # ### commands auto generated by Alembic - please adjust! ###
    with op.batch_alter_table("title_ratings", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_title_ratings_user_id"))

    op.drop_table("title_ratings")
    with op.batch_alter_table("title_labels", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_title_labels_label_id"))

    op.drop_table("title_labels")
    with op.batch_alter_table("title_genres", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_title_genres_genre_id"))

    op.drop_table("title_genres")
    op.drop_table("watchlist_labels")
    with op.batch_alter_table("titles", schema=None) as batch_op:
        batch_op.drop_index("ix_titles_watchlist_id_status")

    op.drop_table("titles")
    op.drop_table("genres")
    # ### end Alembic commands ###
