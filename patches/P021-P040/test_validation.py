import unittest
from profiles import Profile, defaults
from validation import validate_profile

class ValidationTest(unittest.TestCase):
    def test_defaults(self):
        for p in defaults().values():
            self.assertEqual(validate_profile(p), p)
    def test_arabic(self):
        self.assertEqual(validate_profile(Profile('jarvis', ' باتمان ', 'مساعد')).display_name, 'باتمان')
    def test_invalid(self):
        for p in [Profile('../x','A','B'), Profile('a','','B'), Profile('a','A\x00','B'), Profile('a','A','x'*2001), Profile('a',None,'B')]:
            with self.assertRaises(ValueError):
                validate_profile(p)
