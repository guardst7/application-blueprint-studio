"""Bundle the canonical migration and contract assets in source distributions."""

from pathlib import Path
import shutil

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildResources(build_py):
    """Copy resources into the wheel build without duplicating tracked originals."""

    def run(self):
        super().run()
        root = Path(__file__).resolve().parent
        destination = Path(self.build_lib) / "application_blueprint_studio" / "resources"
        for source, child in ((root / "db" / "migrations", "migrations"), (root / "docs" / "schemas", "schemas"),
                              (root / "docs", "docs")):
            shutil.copytree(source, destination / child, dirs_exist_ok=True)


setup(cmdclass={"build_py": BuildResources})
