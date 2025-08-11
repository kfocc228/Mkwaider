from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="crypto-wallet-bot",
    version="1.0.0",
    author="Crypto Bot Developer",
    author_email="developer@example.com",
    description="Telegram-бот для управления крипто-кошельками",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/username/crypto-wallet-bot",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: End Users/Desktop",
        "Topic :: Office/Business :: Financial",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
    python_requires=">=3.8",
    install_requires=requirements,
    entry_points={
        "console_scripts": [
            "crypto-bot=main:main",
        ],
    },
    keywords="telegram bot cryptocurrency wallet blockchain monitoring",
    project_urls={
        "Bug Reports": "https://github.com/username/crypto-wallet-bot/issues",
        "Source": "https://github.com/username/crypto-wallet-bot/",
    },
)
