import math
from collections import Counter
from catalog.models import BookTag, UserPreferredTag, UserSeedBook, Book

def _normalize(counter: dict[int, float]):
    s = sum(counter.values()) or 1.0
    return {k: v/s for k, v in counter.items()}

def _cosine(d1: dict[int,float], d2: dict[int,float]) -> float:
    keys = set(d1) | set(d2)
    num = sum(d1.get(k,0.0) * d2.get(k,0.0) for k in keys)
    den = (sum(v*v for v in d1.values()) ** 0.5) * (sum(v*v for v in d2.values()) ** 0.5)
    return 0.0 if den == 0 else num/den

def user_tag_vector_from_onboarding(user_id: int) -> dict[int,float]:
    """
    Φτιάχνει προφίλ μόνο από τις επιλογές του onboarding:
    - επιλεγμένα tags (με weights)
    - προαιρετικά seed books (μαζεύουμε tags τους)
    """
    c = Counter()
    # 1) δηλωμένα tags
    for tag_id, w in UserPreferredTag.objects.filter(user_id=user_id).values_list("tag_id","weight"):
        c[tag_id] += float(w)

    # 2) seed books -> προσθέτουμε τα tags τους
    seed_book_ids = list(UserSeedBook.objects.filter(user_id=user_id).values_list("book_id", flat=True))
    if seed_book_ids:
        for t_id, cnt in BookTag.objects.filter(book_id__in=seed_book_ids).values_list("tag_id","count"):
            c[t_id] += float(cnt)

    return _normalize(c)

def book_tag_vector(book_id: int) -> dict[int,float]:
    return _normalize(dict(BookTag.objects.filter(book_id=book_id).values_list("tag_id","count")))

def bulk_book_tag_vectors(book_ids: list[int]) -> dict[int, dict[int,float]]:
    """Fetch all book tag vectors in one query"""
    result = {}
    book_tags = BookTag.objects.filter(book_id__in=book_ids).values_list("book_id", "tag_id", "count")
    
    for book_id in book_ids:
        c = Counter()
        for bid, tid, cnt in book_tags:
            if bid == book_id:
                c[tid] = float(cnt)
        result[book_id] = _normalize(c)
    
    return result

def affinity_new_user(user_id: int, book_id: int) -> float:
    return _cosine(user_tag_vector_from_onboarding(user_id), book_tag_vector(book_id))

def bulk_affinity_new_user(user_id: int, book_ids: list[int]) -> dict[int, float]:
    """Calculate affinity for multiple books efficiently"""
    user_vector = user_tag_vector_from_onboarding(user_id)
    book_vectors = bulk_book_tag_vectors(book_ids)
    
    return {
        book_id: _cosine(user_vector, book_vectors.get(book_id, {}))
        for book_id in book_ids
    }