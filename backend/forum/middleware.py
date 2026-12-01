import logging
import time

logger = logging.getLogger('forum.requests')


class RequestLogMiddleware:
    """
    Prints one line per API request in the Django terminal:
    who did it, what they asked for, and the status code the server answered.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = time.monotonic()
        response = self.get_response(request)

        if request.path.startswith('/api/'):
            user = getattr(request, 'user', None)
            if user is not None and getattr(user, 'is_authenticated', False):
                who = f'{user.email} ({user.role})'
            else:
                who = 'anonymous'
            millis = (time.monotonic() - started) * 1000
            logger.info(
                '%s | %s %s -> %s | %.0f ms',
                who, request.method, request.get_full_path(),
                response.status_code, millis,
            )
        return response