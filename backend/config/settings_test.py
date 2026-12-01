from .settings import *  # noqa: F401,F403

# Tests run on a temporary in-memory database, NOT on Supabase.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}
TEST_RUNNER = 'config.test_runner.ManagedModelsTestRunner'

# Keep the test output quiet.
LOGGING = {'version': 1, 'disable_existing_loggers': False}
MIGRATION_MODULES = {'forum': None}  # tests build tables straight from the models