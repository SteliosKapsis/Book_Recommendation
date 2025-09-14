from collections import Counter, defaultdict
from catalog.models import (
    BookTag, UserPreferredTag, UserSeedBook, Book, UserPreferredAuthor, Rating, GBUser
)

def _normalize(counter):
    s = sum(counter.values()) or 1.0
    return {k: v/s for k, v in counter.items()}

def _cosine(d1, d2):
    keys = set(d1) | set(d2)
    num = sum(d1.get(k,0.0) * d2.get(k,0.0) for k in keys)
    den = (sum(v*v for v in d1.values()) ** 0.5) * (sum(v*v for v in d2.values()) ** 0.5)
    return 0.0 if den == 0 else num/den

def bulk_affinity_new_user(user_id, book_ids, top_sim_users=10):
    # --- Bulk fetch all relevant data ---
    all_user_ids = list(GBUser.objects.values_list("id", flat=True))
    user_seed_books = set(UserSeedBook.objects.filter(user_id=user_id).values_list("book_id", flat=True))
    user_rated_books = set(Rating.objects.filter(user_id=user_id, rating__gte=4).values_list("book_id", flat=True))
    user_books = user_seed_books | user_rated_books
    user_authors = set(UserPreferredAuthor.objects.filter(user_id=user_id).values_list("author_id", flat=True))

    # Only consider users who share at least one book or author
    candidate_users = set(
        UserSeedBook.objects.filter(book_id__in=user_books).exclude(user_id=user_id).values_list("user_id", flat=True)
    ) | set(
        UserPreferredAuthor.objects.filter(author_id__in=user_authors).exclude(user_id=user_id).values_list("user_id", flat=True)
    )
    candidate_users = list(candidate_users)

    # Build user vectors in memory
    seed_books = defaultdict(set)
    rated_books = defaultdict(set)
    authors = defaultdict(set)
    for ub in UserSeedBook.objects.filter(user_id__in=candidate_users).values_list("user_id", "book_id"):
        seed_books[ub[0]].add(ub[1])
    for rb in Rating.objects.filter(user_id__in=candidate_users, rating__gte=4).values_list("user_id", "book_id"):
        rated_books[rb[0]].add(rb[1])
    for ua in UserPreferredAuthor.objects.filter(user_id__in=candidate_users).values_list("user_id", "author_id"):
        authors[ua[0]].add(ua[1])

    target_books = Counter(user_books)
    target_authors = Counter(user_authors)
    sims = []
    for uid in candidate_users:
        books = Counter(seed_books[uid] | rated_books[uid])
        auths = Counter(authors[uid])
        sim_books = _cosine(target_books, books)
        sim_authors = _cosine(target_authors, auths)
        sim = 0.7 * sim_books + 0.3 * sim_authors
        if sim > 0:
            sims.append((uid, sim))
    sims.sort(key=lambda x: -x[1])
    sims = sims[:top_sim_users]

    # --- Build user profile vector ---
    c = Counter()
    user_tags = set(UserPreferredTag.objects.filter(user_id=user_id).values_list("tag_id", flat=True))
    # Bulk fetch all BookTags for relevant books
    all_sim_books = set()
    for uid, _ in sims:
        all_sim_books |= seed_books[uid] | rated_books[uid]
    all_sim_books -= user_books
    all_needed_books = all_sim_books | user_books | set(book_ids)
    book_tag_map = defaultdict(list)
    for bid, tid, cnt in BookTag.objects.filter(book_id__in=all_needed_books).values_list("book_id", "tag_id", "count"):
        book_tag_map[bid].append((tid, cnt))
    # 1. Tags from similar users' books
    for uid, sim in sims:
        sim_books = (seed_books[uid] | rated_books[uid]) - user_books
        for bid in sim_books:
            for tid, cnt in book_tag_map.get(bid, []):
                c[tid] += float(cnt) * sim * 2.0
                if tid in user_tags:
                    c[tid] += float(cnt) * sim * 1.0
    # 2. Tags from user's own books
    for bid in user_books:
        for tid, cnt in book_tag_map.get(bid, []):
            c[tid] += float(cnt) * 1.0
    # 3. Tags the user selected
    for tid, w in UserPreferredTag.objects.filter(user_id=user_id).values_list("tag_id", "weight"):
        c[tid] += float(w) * 0.5
    # 4. Authors as tags
    author_books = set(Book.objects.filter(authors__in=user_authors).values_list("id", flat=True))
    for bid in author_books:
        for tid, cnt in book_tag_map.get(bid, []):
            c[tid] += float(cnt) * 0.5
    user_vec = _normalize(c)
    # --- Book tag vectors (bulk) ---
    book_vectors = {}
    for bid in book_ids:
        tagvec = Counter()
        for tid, cnt in book_tag_map.get(bid, []):
            tagvec[tid] = float(cnt)
        book_vectors[bid] = _normalize(tagvec)
    # --- Affinity calculation ---
    return {bid: _cosine(user_vec, book_vectors[bid]) for bid in book_ids}