"""Aviso de nueva versión (sin red: la respuesta de GitHub se simula)."""

import io
import json
import unittest
from contextlib import contextmanager

from gd_brainfuck_importer import __version__, updates


def fake_opener(payload=None, error=None):
    seen = []

    @contextmanager
    def opener(request, timeout):
        seen.append((request, timeout))
        if error:
            raise error
        yield io.BytesIO(json.dumps(payload).encode("utf-8"))
    opener.seen = seen
    return opener


class TestVersions(unittest.TestCase):

    def test_parse(self):
        self.assertEqual(updates.parse_version("v0.4.0"), (0, 4, 0))
        self.assertEqual(updates.parse_version("1.2"), (1, 2))
        self.assertIsNone(updates.parse_version("v1.0-beta"))
        self.assertIsNone(updates.parse_version("latest"))

    def test_is_newer(self):
        self.assertTrue(updates.is_newer("0.4.0", "0.3.0"))
        self.assertTrue(updates.is_newer("0.10.0", "0.9.9"))     # no orden alfabético
        self.assertTrue(updates.is_newer("1.0", "0.9.9"))
        self.assertFalse(updates.is_newer("0.3.0", "0.3.0"))
        self.assertFalse(updates.is_newer("0.3", "0.3.0"))
        self.assertFalse(updates.is_newer("0.2.0", "0.3.0"))
        self.assertFalse(updates.is_newer("raro", "0.3.0"))


class TestLatestRelease(unittest.TestCase):

    def release(self, tag, **extra):
        return {"tag_name": tag, "html_url": f"https://github.com/x/releases/tag/{tag}",
                "name": f"{tag}: algo", "draft": False, "prerelease": False, **extra}

    def test_newer_release_is_reported(self):
        opener = fake_opener(self.release("v99.0.0"))
        found = updates.check_for_update(opener)
        self.assertEqual(found.version, "99.0.0")
        self.assertEqual(found.url, "https://github.com/x/releases/tag/v99.0.0")
        request, timeout = opener.seen[0]
        self.assertEqual(request.full_url, updates.LATEST_URL)
        self.assertEqual(request.get_header("User-agent"), f"gd-brainfuck-importer/{__version__}")
        self.assertEqual(timeout, updates.TIMEOUT)

    def test_same_or_older_is_not_reported(self):
        self.assertIsNone(updates.check_for_update(fake_opener(self.release(f"v{__version__}"))))
        self.assertIsNone(updates.check_for_update(fake_opener(self.release("v0.0.1"))))

    def test_drafts_prereleases_and_odd_tags_are_ignored(self):
        self.assertIsNone(updates.latest_release(fake_opener(self.release("v99.0.0", draft=True))))
        self.assertIsNone(updates.latest_release(fake_opener(self.release("v99.0.0", prerelease=True))))
        self.assertIsNone(updates.latest_release(fake_opener(self.release("nightly"))))

    def test_network_problems_mean_no_notice(self):
        self.assertIsNone(updates.check_for_update(fake_opener(error=OSError("sin red"))))
        self.assertIsNone(updates.check_for_update(fake_opener(payload="no es un objeto")))


if __name__ == "__main__":
    unittest.main()
