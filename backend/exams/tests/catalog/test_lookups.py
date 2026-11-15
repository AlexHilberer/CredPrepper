from rest_framework.exceptions import NotFound

from exams.accounts.user_admin import load_user
from exams.catalog.lookups import load_provider
from exams.store import catalog
from exams.store.records import Provider
from exams.tests.support import StorageTestCase


class LookupTests(StorageTestCase):
    def test_a_missing_provider_or_user_is_a_404(self):
        with self.assertRaisesMessage(NotFound, "Provider not found."):
            load_provider("nope")
        with self.assertRaisesMessage(NotFound, "User not found."):
            load_user("nope")

    def test_known_ones_are_returned(self):
        catalog.save_provider(Provider(slug="az", name="Azure"))
        user = self.make_user("person")
        self.assertEqual((load_provider("az").name, load_user(user.id).id), ("Azure", user.id))
