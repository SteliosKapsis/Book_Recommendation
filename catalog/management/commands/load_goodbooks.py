import csv
import re
from decimal import Decimal
from pathlib import Path
from contextlib import contextmanager

from django.core.management.base import BaseCommand
from django.db import transaction

from catalog.models import (
    GBUser, Author, Tag, Book, BookTag, Rating, ToRead
)

BATCH = 10000


def chunked(iterable, n):
    buf = []
    for row in iterable:
        buf.append(row)
        if len(buf) >= n:
            yield buf
            buf = []
    if buf:
        yield buf


def clean_isbn_text(x):
    """
    Return a digits-only string for ISBN/ISBN13.
    Handles scientific notation like '9.78043902348e+12' safely via Decimal.
    """
    if not x:
        return None
    s = str(x).strip()
    if "e+" in s.lower() or "e-" in s.lower():
        try:
            s = format(Decimal(s), "f")
        except Exception:
            pass
    digits = re.sub(r"\D+", "", s)
    return digits or None


@contextmanager
def atomic_section():
    with transaction.atomic():
        yield


class Command(BaseCommand):
    help = "Load Goodbooks-10k CSVs into DB (books, tags, book_tags, to_read, ratings)."

    def add_arguments(self, parser):
        parser.add_argument("--data-dir", required=True, help="Folder with the 5 CSVs")
        parser.add_argument(
            "--sample-ratings", type=float, default=1.0,
            help="Fraction of ratings to load (0 < f <= 1.0)"
        )

    def handle(self, *args, **opts):
        base = Path(opts["data_dir"])
        if not base.exists():
            raise SystemExit(f"Data dir not found: {base}")

        # 1) TAGS
        self.stdout.write(self.style.MIGRATE_HEADING("Loading tags..."))
        self.load_tags(base / "tags.csv")

        # 2) BOOKS (+AUTHORS)
        self.stdout.write(self.style.MIGRATE_HEADING("Loading books & authors..."))
        self.load_books(base / "books.csv")

        # Build lookup map for book_tags join:
        # goodreads_book_id -> Book.id
        self.stdout.write(self.style.HTTP_INFO("Building lookup map for book_tags..."))
        gr_to_bookid = dict(Book.objects.values_list("goodreads_book_id", "id"))

        # 3) BOOK_TAGS (keyed by goodreads_book_id)
        self.stdout.write(self.style.MIGRATE_HEADING("Loading book_tags..."))
        self.load_book_tags(base / "book_tags.csv", gr_to_bookid)

        # 4) TO_READ (book_id here is dataset book_id 1..10000 -> maps directly to Book.id)
        self.stdout.write(self.style.MIGRATE_HEADING("Loading to_read..."))
        self.load_to_read(base / "to_read.csv")

        # 5) RATINGS (book_id here is dataset book_id 1..10000 -> maps directly to Book.id)
        self.stdout.write(self.style.MIGRATE_HEADING("Loading ratings..."))
        self.load_ratings(base / "ratings.csv", sample=opts["sample_ratings"])

        self.stdout.write(self.style.SUCCESS("All done."))

    # -------------------
    # LOADERS
    # -------------------

    def load_tags(self, path: Path):
        if not path.exists():
            self.stderr.write(self.style.WARNING(f"Missing file: {path}"))
            return
        with atomic_section():
            objs = []
            with path.open(newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for rows in chunked(reader, BATCH):
                    for r in rows:
                        try:
                            tag_id = int(r["tag_id"])
                        except Exception:
                            continue
                        name = (r.get("tag_name") or "").strip()
                        if not name:
                            continue
                        objs.append(Tag(id=tag_id, name=name))
                    Tag.objects.bulk_create(objs, ignore_conflicts=True, batch_size=BATCH)
                    objs.clear()

    def load_books(self, path: Path):
        if not path.exists():
            self.stderr.write(self.style.WARNING(f"Missing file: {path}"))
            return

        books = []
        book_author_pairs = []  # (book_id, author_name)

        with path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for rows in chunked(reader, BATCH):
                for r in rows:
                    try:
                        book_id = int(r["book_id"])
                        goodreads_book_id = int(r["goodreads_book_id"])
                        best_book_id = int(r["best_book_id"])
                        work_id = int(r["work_id"])
                    except Exception:
                        continue

                    isbn = clean_isbn_text(r.get("isbn"))
                    isbn13 = clean_isbn_text(r.get("isbn13"))
                    try:
                        original_publication_year = int(r["original_publication_year"]) if r.get("original_publication_year") else None
                    except Exception:
                        original_publication_year = None

                    avg_rating = float(r["average_rating"]) if r.get("average_rating") else 0.0
                    ratings_count = int(r["ratings_count"]) if r.get("ratings_count") else 0

                    b = Book(
                        id=book_id,
                        goodreads_book_id=goodreads_book_id,
                        best_book_id=best_book_id,
                        work_id=work_id,
                        books_count=int(r.get("books_count") or 0),
                        isbn=isbn,
                        isbn13=isbn13,  # CharField (not numeric!)
                        original_publication_year=original_publication_year,
                        original_title=(r.get("original_title") or None),
                        title=r.get("title") or "",
                        language_code=(r.get("language_code") or None),
                        average_rating=avg_rating,
                        ratings_count=ratings_count,
                        image_url=(r.get("image_url") or None),
                        small_image_url=(r.get("small_image_url") or None),
                    )
                    books.append(b)

                    # authors are like "Author A/Author B"
                    for nm in (r.get("authors") or "").split("/"):
                        nm = nm.strip()
                        if nm:
                            book_author_pairs.append((book_id, nm))

                Book.objects.bulk_create(books, ignore_conflicts=True, batch_size=BATCH)
                books.clear()

        # Authors & M2M mapping
        unique_names = sorted({nm for _, nm in book_author_pairs})
        if unique_names:
            existing = set(Author.objects.filter(name__in=unique_names).values_list("name", flat=True))
            new_authors = [Author(name=nm) for nm in unique_names if nm not in existing]
            Author.objects.bulk_create(new_authors, ignore_conflicts=True, batch_size=BATCH)
            name_to_author = {a.name: a.id for a in Author.objects.filter(name__in=unique_names).only("id", "name")}

            through = Book.authors.through
            rels = []
            for bid, nm in book_author_pairs:
                aid = name_to_author.get(nm)
                if aid:
                    rels.append(through(book_id=bid, author_id=aid))
            for rows in chunked(rels, BATCH):
                through.objects.bulk_create(rows, ignore_conflicts=True, batch_size=BATCH)

    def load_book_tags(self, path: Path, gr_to_bookid: dict):
        if not path.exists():
            self.stderr.write(self.style.WARNING(f"Missing file: {path}"))
            return
        with atomic_section():
            objs = []
            with path.open(newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for rows in chunked(reader, BATCH):
                    for r in rows:
                        try:
                            gr_id = int(r["goodreads_book_id"])
                            tag_id = int(r["tag_id"])
                            count = int(r["count"])
                        except Exception:
                            continue
                        book_id = gr_to_bookid.get(gr_id)
                        if not book_id:
                            continue
                        objs.append(BookTag(book_id=book_id, tag_id=tag_id, count=count))
                    BookTag.objects.bulk_create(objs, ignore_conflicts=True, batch_size=BATCH)
                    objs.clear()

    def load_to_read(self, path: Path):
        """
        to_read.csv: rows are user_id,book_id
        Here, book_id is the dataset's internal Book.id (1..10000) -> map directly.
        """
        if not path.exists():
            self.stderr.write(self.style.WARNING(f"Missing file: {path}"))
            return
        with atomic_section():
            users_to_create = set()
            objs = []
            with path.open(newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for rows in chunked(reader, BATCH):
                    for r in rows:
                        try:
                            uid = int(r["user_id"])
                            book_id = int(r["book_id"])  # direct mapping to Book.id
                        except Exception:
                            continue
                        users_to_create.add(uid)
                        objs.append(ToRead(user_id=uid, book_id=book_id))
                    GBUser.objects.bulk_create([GBUser(id=u) for u in users_to_create],
                                               ignore_conflicts=True, batch_size=BATCH)
                    ToRead.objects.bulk_create(objs, ignore_conflicts=True, batch_size=BATCH)
                    users_to_create.clear(); objs.clear()

    def load_ratings(self, path: Path, sample: float = 1.0):
        """
        ratings.csv: rows are user_id,book_id,rating
        Here, book_id is the dataset's internal Book.id (1..10000) -> map directly.
        """
        if not path.exists():
            self.stderr.write(self.style.WARNING(f"Missing file: {path}"))
            return
        import random
        if not (0 < sample <= 1.0):
            sample = 1.0

        with atomic_section():
            users_to_create = set()
            objs = []
            with path.open(newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for rows in chunked(reader, BATCH * 10):
                    for r in rows:
                        if sample < 1.0 and random.random() > sample:
                            continue
                        try:
                            uid = int(r["user_id"])
                            book_id = int(r["book_id"])   # direct mapping to Book.id
                            rating = int(r["rating"])
                        except Exception:
                            continue
                        users_to_create.add(uid)
                        objs.append(Rating(user_id=uid, book_id=book_id, rating=rating))
                    GBUser.objects.bulk_create([GBUser(id=u) for u in users_to_create],
                                               ignore_conflicts=True, batch_size=BATCH)
                    Rating.objects.bulk_create(objs, ignore_conflicts=True, batch_size=BATCH)
                    users_to_create.clear(); objs.clear()
