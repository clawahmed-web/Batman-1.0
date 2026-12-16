import unittest
from dataclasses import replace
from profiles import defaults

class ProfilesTest(unittest.TestCase):
    def test_six_unique(self):
        self.assertEqual(set(defaults()), {'jarvis','edith','friday','ultron','vision','karen'})
    def test_rename_identity(self):
        p = defaults()['jarvis']
        self.assertEqual(replace(p, display_name='Batman').id, p.id)
    def test_independent_registry(self):
        a = defaults(); a.clear()
        self.assertEqual(len(defaults()), 6)

if __name__ == '__main__': unittest.main()
