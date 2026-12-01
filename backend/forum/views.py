import math
from datetime import timedelta

from django.db.models import Count
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Post, Profile, Topic

EDIT_WINDOW = timedelta(minutes=10)
MAX_TITLE = 200
MAX_BODY = 5000
DEFAULT_PAGE_SIZE = 5
MAX_PAGE_SIZE = 50


# ---------- small helpers ----------

def error(message, code):
    return Response({'detail': message}, status=code)


def clean_text(data, field, max_len):
    """Return (clean_text, None) or (None, error_message)."""
    value = data.get(field) if hasattr(data, 'get') else None
    if not isinstance(value, str) or not value.strip():
        return None, f'"{field}" is required and must be non-empty text.'
    value = value.strip()
    if len(value) > max_len:
        return None, f'"{field}" must be at most {max_len} characters.'
    return value, None


def read_page_params(request):
    """Return (page, page_size, error_message). page is a number or 'last'."""
    params = request.query_params
    try:
        size = int(params.get('page_size', DEFAULT_PAGE_SIZE))
    except ValueError:
        return None, None, '"page_size" must be a whole number.'
    if size < 1 or size > MAX_PAGE_SIZE:
        return None, None, f'"page_size" must be between 1 and {MAX_PAGE_SIZE}.'

    raw_page = params.get('page', '1')
    if raw_page == 'last':
        return 'last', size, None
    try:
        page = int(raw_page)
    except ValueError:
        return None, None, '"page" must be a whole number or "last".'
    if page < 1:
        return None, None, '"page" must be 1 or more.'
    return page, size, None


def resolve_page(count, page, size):
    """Return (page_number, total_pages); page_number is None if it is past the end."""
    total_pages = max(1, math.ceil(count / size))
    if page == 'last':
        page = total_pages
    if page > total_pages:
        return None, total_pages
    return page, total_pages


def page_response(results, count, page, size, total_pages):
    return Response({
        'count': count,
        'page': page,
        'page_size': size,
        'total_pages': total_pages,
        'results': results,
    })


def serialize_topic(topic):
    return {
        'id': topic.id,
        'title': topic.title,
        'created_at': topic.created_at.isoformat(),
        'post_count': getattr(topic, 'post_count', None),
    }


def serialize_posts(posts):
    posts = list(posts)
    ids = {p.author_id for p in posts}
    profiles = {pr.id: pr for pr in Profile.objects.filter(id__in=ids)}
    now = timezone.now()
    result = []
    for p in posts:
        profile = profiles.get(p.author_id)
        left = max(0, int((EDIT_WINDOW - (now - p.created_at)).total_seconds()))
        result.append({
            'id': p.id,
            'topic_id': p.topic_id,
            'parent_id': p.parent_id,
            'author_id': str(p.author_id),
            # Only the part before "@": reads are public, so emails are not exposed.
            'author_name': profile.email.split('@')[0] if profile else 'unknown',
            'author_role': profile.role if profile else 'member',
            'body': p.body,
            'created_at': p.created_at.isoformat(),
            'updated_at': p.updated_at.isoformat() if p.updated_at else None,
            'edit_seconds_left': left,
        })
    return result


# ---------- endpoints ----------

class MeView(APIView):
    """GET /api/me/  ->  who am I and what is my role?  (login required)"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        u = request.user
        return Response({'id': str(u.id), 'email': u.email, 'role': u.role})


class TopicListView(APIView):
    """GET /api/topics/?page=1&page_size=5   POST /api/topics/"""

    def get(self, request):
        page, size, problem = read_page_params(request)
        if problem:
            return error(problem, status.HTTP_400_BAD_REQUEST)

        topics = Topic.objects.annotate(post_count=Count('posts')).order_by('-created_at', '-id')
        count = topics.count()
        page, total_pages = resolve_page(count, page, size)
        if page is None:
            return error('Page not found.', status.HTTP_404_NOT_FOUND)

        start = (page - 1) * size
        items = [serialize_topic(t) for t in topics[start:start + size]]
        return page_response(items, count, page, size, total_pages)

    def post(self, request):
        title, problem = clean_text(request.data, 'title', MAX_TITLE)
        if problem:
            return error(problem, status.HTTP_400_BAD_REQUEST)
        topic = Topic.objects.create(title=title)
        topic.post_count = 0
        return Response(serialize_topic(topic), status=status.HTTP_201_CREATED)


class TopicDetailView(APIView):
    """GET /api/topics/<id>/"""

    def get(self, request, pk):
        topic = Topic.objects.annotate(post_count=Count('posts')).filter(pk=pk).first()
        if topic is None:
            return error('Topic not found.', status.HTTP_404_NOT_FOUND)
        return Response(serialize_topic(topic))


class TopicPostsView(APIView):
    """GET /api/topics/<id>/posts/?page=1&page_size=5   POST /api/topics/<id>/posts/"""

    def get(self, request, pk):
        if not Topic.objects.filter(pk=pk).exists():
            return error('Topic not found.', status.HTTP_404_NOT_FOUND)

        page, size, problem = read_page_params(request)
        if problem:
            return error(problem, status.HTTP_400_BAD_REQUEST)

        # Pagination works on top-level posts (threads). Each page returns its
        # threads together with ALL of their replies, so the tree stays whole.
        posts = list(Post.objects.filter(topic_id=pk).order_by('created_at', 'id'))
        parent_of = {p.id: p.parent_id for p in posts}

        def root_of(post_id):
            while parent_of.get(post_id) is not None:
                post_id = parent_of[post_id]
            return post_id

        root_ids = [p.id for p in posts if p.parent_id is None]
        count = len(root_ids)
        page, total_pages = resolve_page(count, page, size)
        if page is None:
            return error('Page not found.', status.HTTP_404_NOT_FOUND)

        start = (page - 1) * size
        wanted_roots = set(root_ids[start:start + size])
        selected = [p for p in posts if root_of(p.id) in wanted_roots]
        return page_response(serialize_posts(selected), count, page, size, total_pages)

    def post(self, request, pk):
        topic = Topic.objects.filter(pk=pk).first()
        if topic is None:
            return error('Topic not found.', status.HTTP_404_NOT_FOUND)

        body, problem = clean_text(request.data, 'body', MAX_BODY)
        if problem:
            return error(problem, status.HTTP_400_BAD_REQUEST)

        parent = None
        parent_id = request.data.get('parent_id')
        if parent_id is not None:
            if isinstance(parent_id, bool) or not isinstance(parent_id, int):
                return error('"parent_id" must be a number.', status.HTTP_400_BAD_REQUEST)
            parent = Post.objects.filter(pk=parent_id, topic=topic).first()
            if parent is None:
                return error(
                    '"parent_id" must be a post that exists in this topic.',
                    status.HTTP_400_BAD_REQUEST,
                )

        post = Post.objects.create(
            topic=topic, author_id=request.user.id, parent=parent, body=body
        )
        return Response(serialize_posts([post])[0], status=status.HTTP_201_CREATED)


class PostDetailView(APIView):
    """
    PATCH  /api/posts/<id>/   members edit their OWN post, only within 10 minutes
    DELETE /api/posts/<id>/   moderators can delete any post
    """

    def patch(self, request, pk):
        post = Post.objects.filter(pk=pk).first()
        if post is None:
            return error('Post not found.', status.HTTP_404_NOT_FOUND)

        if post.author_id != request.user.id:
            return error('You can only edit your own posts.', status.HTTP_403_FORBIDDEN)

        if timezone.now() - post.created_at > EDIT_WINDOW:
            return error(
                'You can only edit a post within 10 minutes of posting. '
                'This post can no longer be edited.',
                status.HTTP_403_FORBIDDEN,
            )

        body, problem = clean_text(request.data, 'body', MAX_BODY)
        if problem:
            return error(problem, status.HTTP_400_BAD_REQUEST)

        post.body = body
        post.updated_at = timezone.now()
        post.save(update_fields=['body', 'updated_at'])
        return Response(serialize_posts([post])[0])

    def delete(self, request, pk):
        post = Post.objects.filter(pk=pk).first()
        if post is None:
            return error('Post not found.', status.HTTP_404_NOT_FOUND)

        if not request.user.is_moderator:
            return error('Only moderators can delete posts.', status.HTTP_403_FORBIDDEN)

        post.delete()  # replies are removed by the database (ON DELETE CASCADE)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ActiveTopicsView(APIView):
    """GET /api/analytics/active-topics/  ->  topics with the most posts"""

    def get(self, request):
        topics = (
            Topic.objects.annotate(post_count=Count('posts'))
            .order_by('-post_count', 'title')[:10]
        )
        return Response([serialize_topic(t) for t in topics])