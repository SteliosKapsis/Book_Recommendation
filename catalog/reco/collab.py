from catalog.models import Rating, GBUser
from collections import defaultdict
import math

def get_user_ratings(user_id):
    """Returns {book_id: rating} for a user."""
    return dict(Rating.objects.filter(user_id=user_id).values_list("book_id", "rating"))

def cosine_sim(u1, u2):
    """Cosine similarity between two dicts of ratings."""
    common = set(u1) & set(u2)
    if not common:
        return 0.0
    v1 = [u1[b] for b in common]
    v2 = [u2[b] for b in common]
    num = sum(a*b for a, b in zip(v1, v2))
    den = math.sqrt(sum(a*a for a in v1)) * math.sqrt(sum(b*b for b in v2))
    return num / den if den else 0.0

def get_similar_users(user_id, top_n=30):
    """Find top N users most similar to user_id."""
    target = get_user_ratings(user_id)
    if not target:
        return []
    all_users = GBUser.objects.exclude(id=user_id).values_list("id", flat=True)
    sims = []
    for uid in all_users:
        ur = get_user_ratings(uid)
        sim = cosine_sim(target, ur)
        if sim > 0:
            sims.append((uid, sim))
    sims.sort(key=lambda x: -x[1])
    return sims[:top_n]

def collaborative_score(user_id, book_id, top_n=30):
    """Weighted average rating for book_id from users similar to user_id."""
    sims = get_similar_users(user_id, top_n)
    if not sims:
        return None
    num, den = 0.0, 0.0
    for uid, sim in sims:
        r = Rating.objects.filter(user_id=uid, book_id=book_id).first()
        if r:
            num += sim * r.rating
            den += sim
    return (num / den) if den else None

def bulk_collaborative_scores(user_id, book_ids, top_n=30):
    """Returns {book_id: collab_score} for all book_ids."""
    sims = get_similar_users(user_id, top_n)
    if not sims:
        return {bid: None for bid in book_ids}
    # Gather all ratings for these books from similar users
    ratings = Rating.objects.filter(user_id__in=[uid for uid, _ in sims], book_id__in=book_ids)
    # {book_id: [(rating, sim), ...]}
    book_ratings = defaultdict(list)
    sim_dict = dict(sims)
    for r in ratings:
        book_ratings[r.book_id].append((r.rating, sim_dict.get(r.user_id, 0)))
    result = {}
    for bid in book_ids:
        vals = book_ratings.get(bid, [])
        num, den = 0.0, 0.0
        for rating, sim in vals:
            num += sim * rating
            den += sim
        result[bid] = (num / den) if den else None
    return result