
# Create your models here.
from django.db import models
from django.utils import timezone


# These models map to the tables you already created in Supabase.
# managed = False tells Django NOT to create or change those tables.


class Profile(models.Model):
    id = models.UUIDField(primary_key=True)
    email = models.TextField()
    role = models.TextField(default='member')

    class Meta:
        managed = False
        db_table = 'profiles'


class Topic(models.Model):
    id = models.BigAutoField(primary_key=True)
    title = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        managed = False
        db_table = 'topics'


class Post(models.Model):
    id = models.BigAutoField(primary_key=True)
    topic = models.ForeignKey(
        Topic, on_delete=models.DO_NOTHING, db_column='topic_id', related_name='posts'
    )
    author_id = models.UUIDField()
    parent = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.DO_NOTHING,
        db_column='parent_id', related_name='replies',
    )
    body = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'posts'