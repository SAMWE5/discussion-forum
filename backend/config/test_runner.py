from django.apps import apps
from django.test.runner import DiscoverRunner


class ManagedModelsTestRunner(DiscoverRunner):
    """
    Our models are unmanaged (the tables already exist in Supabase).
    For tests only, treat them as managed so the temporary database gets the tables.
    """

    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        self._unmanaged = [m for m in apps.get_models() if not m._meta.managed]
        for model in self._unmanaged:
            model._meta.managed = True

    def teardown_test_environment(self, **kwargs):
        for model in self._unmanaged:
            model._meta.managed = False
        super().teardown_test_environment(**kwargs)