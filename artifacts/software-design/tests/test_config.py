import unittest

from grazioso.config import ConfigError, Settings


class SettingsTests(unittest.TestCase):
    def test_missing_credentials_raise_config_error(self):
        with self.assertRaises(ConfigError) as caught:
            Settings.from_env({})
        self.assertIn("AAC_USER", str(caught.exception))
        self.assertIn("AAC_PASSWORD", str(caught.exception))

    def test_defaults_are_applied(self):
        settings = Settings.from_env({"AAC_USER": "u", "AAC_PASSWORD": "p"})
        self.assertEqual(settings.host, "localhost")
        self.assertEqual(settings.port, 27017)
        self.assertEqual(settings.database, "aac")
        self.assertEqual(settings.collection, "animals")
        self.assertFalse(settings.dash_debug)
        self.assertEqual(settings.dash_host, "127.0.0.1")

    def test_values_come_from_environment(self):
        settings = Settings.from_env(
            {
                "AAC_USER": "reader",
                "AAC_PASSWORD": "secret",
                "AAC_HOST": "db.example",
                "AAC_PORT": "27018",
                "AAC_TLS": "true",
                "AAC_DASH_DEBUG": "1",
            }
        )
        self.assertEqual(settings.username, "reader")
        self.assertEqual(settings.host, "db.example")
        self.assertEqual(settings.port, 27018)
        self.assertTrue(settings.tls)
        self.assertTrue(settings.dash_debug)

    def test_password_is_not_in_repr(self):
        settings = Settings.from_env({"AAC_USER": "u", "AAC_PASSWORD": "topsecret"})
        self.assertNotIn("topsecret", repr(settings))

    def test_bad_port_is_rejected(self):
        for bad in ("abc", "0", "70000"):
            with self.subTest(port=bad):
                with self.assertRaises(ConfigError):
                    Settings.from_env({"AAC_USER": "u", "AAC_PASSWORD": "p", "AAC_PORT": bad})

    def test_bad_boolean_is_rejected(self):
        with self.assertRaises(ConfigError):
            Settings.from_env({"AAC_USER": "u", "AAC_PASSWORD": "p", "AAC_TLS": "maybe"})


if __name__ == "__main__":
    unittest.main()
