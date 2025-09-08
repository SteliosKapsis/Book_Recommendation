from django.db import models

class GBUser(models.Model):  
    id = models.IntegerField(primary_key=True)

class Author(models.Model):
    name = models.CharField(max_length=255, unique=True)

class Tag(models.Model): 
    id = models.IntegerField(primary_key=True)  
    name = models.CharField(max_length=255, unique=True)

class Book(models.Model): 
    id = models.IntegerField(primary_key=True)  
    goodreads_book_id = models.BigIntegerField()
    best_book_id = models.BigIntegerField()
    work_id = models.BigIntegerField()  
    books_count = models.IntegerField(null=True)
    isbn = models.CharField(max_length=40, null=True, blank=True)
    isbn13 = models.CharField(max_length=20, null=True, blank=True)
    authors = models.ManyToManyField(Author, related_name="books")
    original_publication_year = models.IntegerField(null=True)
    original_title = models.CharField(max_length=500, null=True, blank=True)
    title = models.CharField(max_length=500)
    language_code = models.CharField(max_length=16, null=True, blank=True)
    average_rating = models.DecimalField(max_digits=3, decimal_places=2)  # 1–5
    ratings_count = models.IntegerField()
    image_url = models.URLField(null=True, blank=True)
    small_image_url = models.URLField(null=True, blank=True)
    tags = models.ManyToManyField(Tag, through="BookTag", related_name="books")

class BookTag(models.Model):  
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    tag  = models.ForeignKey(Tag, on_delete=models.CASCADE)
    count = models.IntegerField()

    class Meta:
        unique_together = [("book", "tag")]

class Rating(models.Model):  
    user = models.ForeignKey(GBUser, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField()  

    class Meta:
        indexes = [
            models.Index(fields=["user", "book"]),
            models.Index(fields=["book"]),
        ]
        unique_together = [("user", "book")]

class ToRead(models.Model):  
    user = models.ForeignKey(GBUser, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)

    class Meta:
        indexes = [models.Index(fields=["user"]), models.Index(fields=["book"])]
        unique_together = [("user", "book")]

class BookStat(models.Model):
    book = models.OneToOneField(Book, on_delete=models.CASCADE, primary_key=True)
    popularity = models.FloatField()      
    mean_rating = models.FloatField()   


class UserProfile(models.Model):
    user = models.OneToOneField(GBUser, on_delete=models.CASCADE, primary_key=True)
    # sliders (0..1): πόσο βάρος να δίνουμε στο κάθε κριτήριο
    w_popularity = models.FloatField(default=0.33)
    w_quality    = models.FloatField(default=0.33) 
    w_affinity   = models.FloatField(default=0.34)
    onboarded    = models.BooleanField(default=False)

class UserPreferredTag(models.Model):
    user = models.ForeignKey(GBUser, on_delete=models.CASCADE)
    tag  = models.ForeignKey(Tag, on_delete=models.CASCADE)
    weight = models.FloatField(default=1.0)  # π.χ. 0.5..1.5 για ένταση προτίμησης
    class Meta:
        unique_together = [("user", "tag")]

class UserSeedBook(models.Model):
    user = models.ForeignKey(GBUser, on_delete=models.CASCADE)
    book = models.ForeignKey(Book, on_delete=models.CASCADE)
    class Meta:
        unique_together = [("user", "book")]

class UserPreferredAuthor(models.Model):
    user = models.ForeignKey(GBUser, on_delete=models.CASCADE)
    author = models.ForeignKey(Author, on_delete=models.CASCADE)
    weight = models.FloatField(default=1.0)
    class Meta:
        unique_together = [("user", "author")]

