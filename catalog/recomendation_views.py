from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from catalog.models import Book, UserProfile, UserPreferredTag, BookTag
from catalog.reco.fuzzy import score as fuzzy_score_fn
from catalog.reco.affinity import bulk_affinity_new_user

@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def recommend(request):
    """
    /api/recommend - OPTIMIZED VERSION
    """
    # --- Resolve GBUser id ---
    link = getattr(request.user, "gb_link", None)
    gb_id = getattr(link, "gbuser_id", None)

    if gb_id is None:
        try:
            if request.method == "POST":
                gb_id = int((request.data or {}).get("user_id"))
            else:
                gb_id = int(request.GET.get("user_id"))
        except Exception:
            return Response({"detail": "No GBUser link and no user_id provided."}, status=400)

    # --- Params ---
    if request.method == "POST":
        data = request.data or {}
        limit = int(data.get("limit", 20))
        try:
            blend = float(data.get("blend", 0.5))
        except Exception:
            blend = 0.5
    else:
        limit = int(request.GET.get("limit", 20))
        try:
            blend = float(request.GET.get("blend", 0.5))
        except Exception:
            blend = 0.5
    blend = max(0.0, min(1.0, blend))

    # --- Candidate books ---
    user_tags = list(
        UserPreferredTag.objects
        .filter(user_id=gb_id)
        .values_list("tag_id", flat=True)
    )

    if user_tags:
        candidate_book_ids = list(
            BookTag.objects.filter(tag_id__in=user_tags)
            .values_list("book_id", flat=True)
            .distinct()
        )
        books_qs = Book.objects.filter(id__in=candidate_book_ids)
    else:
        books_qs = Book.objects.all()

    # Get more candidates for better filtering
    candidate_limit = min(1000, limit * 10)
    
    books_qs = (
        books_qs
        .only(
            "id",
            "title",
            "average_rating", 
            "ratings_count",
            "small_image_url",
            "bookstat__popularity",
            "bookstat__mean_rating",
        )
        .select_related("bookstat")
        .order_by('-ratings_count')  # Add basic ordering
    )[:candidate_limit]

    # Convert to list to get IDs
    books_list = list(books_qs)
    book_ids = [b.id for b in books_list]
    
    # BULK calculate affinities (single DB query)
    affinities = bulk_affinity_new_user(gb_id, book_ids)

    # --- Weights ---
    prof = UserProfile.objects.filter(user_id=gb_id).first()
    w_pop = getattr(prof, "w_popularity", 0.33) if prof else 0.33
    w_qual = getattr(prof, "w_quality", 0.33) if prof else 0.33
    w_aff  = getattr(prof, "w_affinity", 0.34) if prof else 0.34

    # --- Process books with pre-calculated affinities ---
    payload = []
    for b in books_list:
        st = getattr(b, "bookstat", None)
        if not st:
            continue

        pop = float(st.popularity)
        mr  = float(st.mean_rating)
        aff = affinities.get(b.id, 0.0)  # Pre-calculated!

        fz = float(fuzzy_score_fn(pop, mr, aff))
        comp = (w_pop * pop) + (w_qual * (mr / 5.0)) + (w_aff * aff)
        final = (blend * fz) + ((1.0 - blend) * comp)

        payload.append({
            "book_id": b.id,
            "title": b.title,
            "image": b.small_image_url,
            "score": round(final, 4),
            "explain": {
                "fuzzy_score": round(fz, 4),
                "components": {
                    "popularity": round(pop, 3),
                    "mean_rating": mr,
                    "mean_rating_norm": round(mr/5.0, 3),
                    "affinity": round(aff, 3),
                },
                "weights": {
                    "w_popularity": w_pop,
                    "w_quality": w_qual,
                    "w_affinity": w_aff,
                    "blend": blend
                }
            }
        })

    payload.sort(key=lambda x: x["score"], reverse=True)
    return Response(payload[:max(1, min(100, limit))])