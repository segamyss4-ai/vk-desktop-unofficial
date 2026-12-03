import unittest
from vk_desktop import SECTIONS, destination


class NavigationTest(unittest.TestCase):
    def test_sections_and_accounts(self):
        for uri in [*SECTIONS.values(), "https://id.vk.com/auth", "https://login.vk.ru",
                    "https://M.VK.COM:443/mail"]:
            with self.subTest(uri=uri):
                self.assertEqual(destination(uri), "internal")

    def test_external(self):
        for uri in ["https://example.org", "https://vk.com.example.org", "https://myvk.com",
                    "http://vk.com", "https://vk.com:444", "https://vk.com/away.php?to=x"]:
            with self.subTest(uri=uri):
                self.assertEqual(destination(uri), "external")

    def test_blocked(self):
        for uri in ["", "file:///etc/hosts", "javascript:void(0)", "https://vk.com@elsewhere.org",
                    "https://vk.com:bad", "https://[bad", "data:text/html,test",
                    "https://vk.com\\@elsewhere.org", "https://vk.\ncom", "//vk.com"]:
            with self.subTest(uri=uri):
                self.assertEqual(destination(uri), "blocked")


if __name__ == "__main__":
    unittest.main()
