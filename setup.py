"""Package metadata for eduDownload."""

from setuptools import find_packages, setup


setup(
    name="eduDownload",
    version="0.3.0",
    description="CLI downloader for visible Eduvidual course materials.",
    packages=find_packages(),
    python_requires=">=3.11",
    install_requires=[
        "httpx",
        "beautifulsoup4",
        "lxml",
        "rich",
        "tqdm",
    ],
    entry_points={
        "console_scripts": [
            "edudownload=eduDownload.cli_tool:main",
        ],
    },
)
