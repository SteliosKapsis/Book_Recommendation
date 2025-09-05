from django.core.management.base import BaseCommand
from django.db.models import Count, Avg
from math import log1p
from catalog.models import Rating, BookStat

class Command(BaseCommand):
    help = "Compute BookStat (popularity, mean_rating) for fuzzy input"

    def handle(self, *args, **kwargs):
        # Aggregate number of ratings and mean rating per book
        agg = (Rating.objects
               .values("book_id")
               .annotate(n=Count("id"), mr=Avg("rating")))

        # Normalize popularity as log1p(n) / max_log
        counts = [a["n"] for a in agg]
        max_log = max((log1p(c) for c in counts), default=1.0)

        # Write into BookStat
        for a in agg:
            pop = log1p(a["n"]) / max_log
            mr = float(a["mr"]) if a["mr"] is not None else 0.0  # ratings are 1..5
            BookStat.objects.update_or_create(
                book_id=a["book_id"],
                defaults={"popularity": pop, "mean_rating": mr}
            )
