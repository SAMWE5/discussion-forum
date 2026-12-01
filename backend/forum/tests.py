import uuid
from datetime import timedelta
from unittest import mock

from django.utils import timezone
from rest_framework.test import APITestCase

from .models import Post, Profile, Topic

MEMBER_ID = uuid.uuid4()
OTHER_ID = uuid.uuid4()
MOD_ID = uuid.uuid4()

TOKENS = {
    'member-token': (MEMBER_ID, 'member@test.com'),
    'other-token': (OTHER_ID, 'other@test.com'),
    'mod-token': (MOD_ID, 'mod@test.com'),
}


class FakeSupabaseResponse:
    def __init__(self, status_code, data=None):
        self.status_code = status_code
        self._data = data or {}

    def json(self):
        return self._data


def fake_supabase_get(url, headers=None, timeout=None):
    """Stands in for Supabase Auth, so tests never need the internet."""
    token = headers['Authorization'].split()[1]
    if token in TOKENS:
        user_id, email = TOKENS[token]
        return FakeSupabaseResponse(200, {'id': str(user_id), 'email': email})
    return FakeSupabaseResponse(401)


class ForumApiTests(APITestCase):
    def setUp(self):
        patcher = mock.patch('forum.authentication.requests.get', fake_supabase_get)
        patcher.start()
        self.addCleanup(patcher.stop)

        Profile.objects.create(id=MEMBER_ID, email='member@test.com', role='member')
        Profile.objects.create(id=OTHER_ID, email='other@test.com', role='member')
        Profile.objects.create(id=MOD_ID, email='mod@test.com', role='moderator')

        self.topic = Topic.objects.create(title='Project help')
        self.post = Post.objects.create(
            topic=self.topic, author_id=MEMBER_ID, body='How do JWTs work?'
        )

    def login(self, name):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {name}-token')

    # --- 1. SUCCESS: a member replies to a post -> 201 -----------------------
    def test_member_can_reply_to_a_post(self):
        self.login('member')
        response = self.client.post(
            f'/api/topics/{self.topic.id}/posts/',
            {'body': 'A signed token.', 'parent_id': self.post.id},
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['parent_id'], self.post.id)
        self.assertEqual(Post.objects.count(), 2)

    # --- 2. BAD INPUT: an empty body -> 400 ----------------------------------
    def test_empty_post_body_is_rejected(self):
        self.login('member')
        response = self.client.post(
            f'/api/topics/{self.topic.id}/posts/', {'body': '   '}, format='json'
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Post.objects.count(), 1)

    # --- 3. WRONG ROLE: a member cannot delete a post -> 403 -----------------
    def test_member_cannot_delete_a_post(self):
        self.login('member')
        response = self.client.delete(f'/api/posts/{self.post.id}/')
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Post.objects.filter(id=self.post.id).exists())

    # --- 4. ROLE RULE: a moderator can delete any post -> 204 ----------------
    def test_moderator_can_delete_any_post(self):
        self.login('mod')
        response = self.client.delete(f'/api/posts/{self.post.id}/')
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Post.objects.filter(id=self.post.id).exists())

    # --- 5. TIME RULE: editing after 10 minutes -> 403 -----------------------
    def test_member_cannot_edit_after_ten_minutes(self):
        Post.objects.filter(id=self.post.id).update(
            created_at=timezone.now() - timedelta(minutes=11)
        )
        self.login('member')
        response = self.client.patch(
            f'/api/posts/{self.post.id}/', {'body': 'too late'}, format='json'
        )
        self.assertEqual(response.status_code, 403)
        self.assertIn('10 minutes', response.json()['detail'])

    # --- 6. SUCCESS: editing your own post within 10 minutes -> 200 ----------
    def test_member_can_edit_own_post_within_ten_minutes(self):
        self.login('member')
        response = self.client.patch(
            f'/api/posts/{self.post.id}/', {'body': 'edited'}, format='json'
        )
        self.assertEqual(response.status_code, 200)
        self.post.refresh_from_db()
        self.assertEqual(self.post.body, 'edited')

    # --- 7. WRONG USER: editing someone else's post -> 403 -------------------
    def test_member_cannot_edit_someone_elses_post(self):
        self.login('other')
        response = self.client.patch(
            f'/api/posts/{self.post.id}/', {'body': 'hacked'}, format='json'
        )
        self.assertEqual(response.status_code, 403)

    # --- 8. NO LOGIN: writing without a token -> 401; reading is public ------
    def test_login_needed_to_write_but_not_to_read(self):
        self.assertEqual(self.client.get('/api/topics/').status_code, 200)
        response = self.client.post('/api/topics/', {'title': 'x'}, format='json')
        self.assertEqual(response.status_code, 401)

    # --- 9. MISSING RECORD: unknown topic -> 404 -----------------------------
    def test_missing_topic_returns_404(self):
        response = self.client.get('/api/topics/9999/')
        self.assertEqual(response.status_code, 404)

    # --- 10. PAGINATION: threads are split across pages ----------------------
    def test_posts_are_paginated(self):
        for i in range(6):
            Post.objects.create(topic=self.topic, author_id=MEMBER_ID, body=f'thread {i}')
        url = f'/api/topics/{self.topic.id}/posts/'

        first = self.client.get(url, {'page': 1, 'page_size': 5}).json()
        self.assertEqual(first['count'], 7)
        self.assertEqual(first['total_pages'], 2)
        self.assertEqual(len(first['results']), 5)

        second = self.client.get(url, {'page': 'last', 'page_size': 5}).json()
        self.assertEqual(second['page'], 2)
        self.assertEqual(len(second['results']), 2)

        self.assertEqual(self.client.get(url, {'page': 9}).status_code, 404)
        self.assertEqual(self.client.get(url, {'page': 'abc'}).status_code, 400)