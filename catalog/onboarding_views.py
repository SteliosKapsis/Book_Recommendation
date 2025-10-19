# catalog/api_onboarding.py
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.db.models import Count
from catalog.models import (
    Tag, Book, Author, BookTag,
    UserProfile, UserPreferredTag, UserSeedBook, UserPreferredAuthor
)
import logging
logger = logging.getLogger("django")

TOP_N = 100

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def onboard_options(request):
    top_tags = (
        BookTag.objects.values("tag_id")
        .annotate(n=Count("book_id"))
        .order_by("-n")[:TOP_N]
    )
    tag_ids = [t["tag_id"] for t in top_tags]
    tags = list(Tag.objects.filter(id__in=tag_ids).values("id", "name"))

    top_authors = (
        Author.objects
        .annotate(n=Count("books"))
        .order_by("-n").values("id", "name")[:TOP_N]
    )

    books = list(
        Book.objects.order_by("-ratings_count")
        .values("id", "title", "small_image_url")[:TOP_N]
    )

    return Response({"tags": tags, "authors": list(top_authors), "books": books})

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def onboard_submit(request):
    """
    Body JSON:
    {
      "tags": [{"id": 42, "weight": 1.0}, ...],
      "authors": [{"id": 77, "weight": 1.0}],      (optional)
      "seed_books": [101, 202, 303],               (optional)
      "weights": {"popularity":0.33, "quality":0.33, "affinity":0.34}  (optional)
    }
    """
    logger.info("onboard_submit received: %s", request.data)

    # 🚩 read GBUser id from the JWT-mapped link
    link = getattr(request.user, "gb_link", None)
    if not link:
        return Response({"detail": "Account not linked to GBUser."}, status=400)
    gb_id = link.gbuser_id

    data = request.data

    # Profile sliders
    w = data.get("weights") or {}
    prof, _ = UserProfile.objects.get_or_create(user_id=gb_id)
    prof.w_popularity = float(w.get("popularity", 0.33))
    prof.w_quality    = float(w.get("quality", 0.33))
    prof.w_affinity   = float(w.get("affinity", 0.34))
    prof.onboarded    = True
    prof.save()

    # Clear previous choices (idempotent)
    UserPreferredTag.objects.filter(user_id=gb_id).delete()
    UserPreferredAuthor.objects.filter(user_id=gb_id).delete()
    UserSeedBook.objects.filter(user_id=gb_id).delete()

    # Save new tags
    for t in data.get("tags", []):
        UserPreferredTag.objects.get_or_create(
            user_id=gb_id, tag_id=int(t["id"]),
            defaults={"weight": float(t.get("weight", 1.0))}
        )

    # Save authors
    for a in data.get("authors", []):
        UserPreferredAuthor.objects.get_or_create(
            user_id=gb_id, author_id=int(a["id"]),
            defaults={"weight": float(a.get("weight", 1.0))}
        )

    # Save seed books
    for bid in data.get("seed_books", []):
        UserSeedBook.objects.get_or_create(user_id=gb_id, book_id=int(bid))

    return Response({"ok": True})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def onboarding_status(request):
    gb_id = request.user.gb_link.gbuser_id
    prof = UserProfile.objects.filter(user_id=gb_id).first()
    onboarded = getattr(prof, "onboarded", False)
    return Response({"onboarded": onboarded})



@api_view(["GET"])
@permission_classes([IsAuthenticated])
def onboarding_choices(request):
    link = getattr(request.user, "gb_link", None)
    gb_id = getattr(link, "gbuser_id", None)
    if not gb_id:
        return Response({"detail": "No GBUser link."}, status=400)

    tags = list(
        UserPreferredTag.objects.filter(user_id=gb_id)
        .select_related("tag")
        .values("tag_id", "tag__name", "weight")
    )
    books = list(
        UserSeedBook.objects.filter(user_id=gb_id)
        .select_related("book")
        .values("book_id", "book__title", "book__small_image_url")
    )
    authors = list(
        UserPreferredAuthor.objects.filter(user_id=gb_id)
        .select_related("author")
        .values("author_id", "author__name", "weight")
    )
    return Response({
        "tags": tags,
        "books": books,
        "authors": authors,
    })