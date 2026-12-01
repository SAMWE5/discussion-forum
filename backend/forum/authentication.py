import uuid

import requests
from django.conf import settings
from rest_framework import authentication, exceptions

from .models import Profile


class ServiceUnavailable(exceptions.APIException):
    status_code = 503
    default_detail = 'Could not reach the login service. Try again.'
    default_code = 'service_unavailable'


class SupabaseUser:
    """The logged-in person, as Django sees them for one request."""

    is_authenticated = True
    is_anonymous = False

    def __init__(self, user_id, email, role):
        self.id = user_id
        self.email = email
        self.role = role

    @property
    def is_moderator(self):
        return self.role == 'moderator'


class SupabaseAuthentication(authentication.BaseAuthentication):
    """
    1. Reads the token from the header:  Authorization: Bearer <token>
    2. Asks Supabase Auth who the token belongs to (so the token is really checked).
    3. Reads the person's role (member / moderator) from the profiles table.
    """

    def authenticate_header(self, request):
        # Makes DRF answer 401 (not 403) when there is no valid login.
        return 'Bearer'

    def authenticate(self, request):
        header = request.headers.get('Authorization', '')
        if not header:
            return None  # not logged in; the permission class will answer 401

        parts = header.split()
        if len(parts) != 2 or parts[0].lower() != 'bearer':
            raise exceptions.AuthenticationFailed(
                'Authorization header must look like: Bearer <token>'
            )
        token = parts[1]

        try:
            response = requests.get(
                f'{settings.SUPABASE_URL}/auth/v1/user',
                headers={
                    'apikey': settings.SUPABASE_ANON_KEY,
                    'Authorization': f'Bearer {token}',
                },
                timeout=10,
            )
        except requests.RequestException:
            raise ServiceUnavailable()

        if response.status_code != 200:
            raise exceptions.AuthenticationFailed('Invalid or expired token.')

        data = response.json()
        user_id = uuid.UUID(data['id'])
        profile = Profile.objects.filter(id=user_id).first()
        role = profile.role if profile else 'member'

        return (SupabaseUser(user_id, data.get('email'), role), token)