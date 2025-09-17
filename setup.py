from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="clipgenius-ai",
    version="0.1.0",
    author="Carlo Musongela",
    author_email="carlomusongela1@gmail.com",
    description="An AI-powered tool to transform long videos into engaging short clips",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/mcleroi01/clipgenius-ai",
    packages=find_packages(),
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
    python_requires='>=3.8',
    install_requires=[
        line.strip() for line in open('requirements.txt') 
        if line.strip() and not line.startswith('#')
    ],
    entry_points={
        'console_scripts': [
            'clipgenius=app.main:main',
        ],
    },
    include_package_data=True,
)
