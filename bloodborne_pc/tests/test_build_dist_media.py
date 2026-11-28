"""GitHub-only media (scripts/build_dist.py github_only_media) stay out of the release zip: the README
animations and the social preview card are for the repository page, not for players."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("build_dist", ROOT / "scripts" / "build_dist.py")
build_dist = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build_dist)


class GithubOnlyMediaTests(unittest.TestCase):
    def test_animations_and_social_card_are_left_out(self):
        for name in ("dlss45-vs-dlss5-4.4.1.webp", "launcher-4.4.1-tour.webp", "TOUR.WEBP",
                     "launcher-4.4.1-tour.mp4", "social-preview.png"):
            self.assertTrue(build_dist.github_only_media(name), name)

    def test_readme_screenshots_and_logo_ship(self):
        for name in ("launcher-4.4.1-home.png", "sunbros-logo.png", "trophy-notifications.gif", "guide.jpg"):
            self.assertFalse(build_dist.github_only_media(name), name)

    def test_package_sh_removes_the_same_files(self):
        script = (ROOT / "bloodborne_pc" / "packaging" / "windows" / "package.sh").read_text(encoding="utf-8")
        for pattern in ("docs/images/*.webp", "docs/images/*.mp4", "docs/images/social-preview.png"):
            self.assertIn(pattern, script)


class ZipCompressionTests(unittest.TestCase):
    """The release zip stays Deflate, so zipfile (the launcher's updater) and Explorer open it."""

    def make_package(self, base):
        package = base / "bbport-windows-test"
        (package / "bin").mkdir(parents=True)
        (package / "bin" / "game.dll").write_bytes(bytes(range(256)) * 400)
        (package / "README.md").write_text("Ünïcode name check\n" * 50, encoding="utf-8")
        (package / "docs" / "images").mkdir(parents=True)
        (package / "docs" / "images" / "shot ünï.png").write_bytes(b"\x89PNG" + b"\0" * 1000)
        return package

    def check_zip(self, path, package):
        import zipfile
        with zipfile.ZipFile(path) as archive:
            self.assertIsNone(archive.testzip())
            infos = {info.filename: info for info in archive.infolist() if not info.is_dir()}
            self.assertEqual(set(infos), {"bbport-windows-test/bin/game.dll", "bbport-windows-test/README.md",
                                          "bbport-windows-test/docs/images/shot ünï.png"})
            for name, info in infos.items():
                self.assertEqual(info.compress_type, zipfile.ZIP_DEFLATED, name)
                self.assertEqual(archive.read(name), (package.parent / name).read_bytes(), name)

    def test_create_zip_archive_with_and_without_7zip(self):
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            package = self.make_package(base)
            out = build_dist.create_zip_archive(package, base / "a.zip", "bbport-windows-test")
            self.check_zip(out, package)
            with mock.patch.object(build_dist, "seven_zip_exe", return_value=None):
                out = build_dist.create_zip_archive(package, base / "b.zip", "bbport-windows-test")
            self.check_zip(out, package)

    def test_recompress_keeps_entries(self):
        import tempfile
        import zipfile
        if not build_dist.seven_zip_exe():
            self.skipTest("7-Zip not installed")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            package = self.make_package(base)
            path = base / "c.zip"
            with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as archive:
                for file in sorted(package.rglob("*")):
                    if file.is_file():
                        archive.write(file, file.relative_to(base).as_posix())
            self.assertTrue(build_dist.recompress_zip(path))
            self.check_zip(path, package)


if __name__ == "__main__":
    unittest.main()
