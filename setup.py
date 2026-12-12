from setuptools import setup, find_packages

setup(
    name="daming-os",
    version="2.1.0",
    description="Local-first persistent memory (Hot/Warm/Cold + KG), self-correcting Active Memory MCP server & self-evolving SKILL.md runtime for Muse, OpenClaw & AI Agents",
    author="dylanma8232-art",
    packages=find_packages(),
    package_data={"daming_os": ["resources/daming-memory/SKILL.md", "resources/daming-recall/SKILL.md"]},
    install_requires=[],
    extras_require={
        "semantic": ["numpy>=1.23", "onnxruntime>=1.19", "tokenizers>=0.20"],
        "vector": ["lancedb>=0.6.0"],
        "llm": ["litellm>=1.0.0"],
        "webhook": ["requests>=2.0.0"],
        "tokens": ["tiktoken>=0.5.0"],
        "full": ["lancedb>=0.6.0", "litellm>=1.0.0", "requests>=2.0.0", "tiktoken>=0.5.0"],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: Other/Proprietary License",
        "Operating System :: OS Independent",
    ],
    entry_points={
        "console_scripts": [
            "daming-os=daming_os.cli:main",
        ],
    },
    python_requires=">=3.9",
)
