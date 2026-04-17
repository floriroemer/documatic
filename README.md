# Documatic

Intelligent Python documentation generator with interactive web UI.

## Features

- 🔍 **Smart Parsing** — Extracts structured documentation from Python source code using AST analysis
- 🌐 **Interactive Web UI** — Live-preview documentation server with FastAPI
- 📄 **Beautiful Output** — Generates clean, responsive HTML documentation
- ⚡ **Live Reload** — Watch mode auto-rebuilds documentation on file changes
- 🎨 **Theming** — Customizable HTML themes
- 📦 **Modern Python** — Built with Pydantic v2, Click, and Rich

## Quick Start

### Install

```bash
pip install documatic
```

### Initialize a project

```bash
documatic init
```

This creates a `documatic.toml` configuration file in your project.

### Build documentation

```bash
documatic build ./my_package -o ./docs
```

### Live preview

```bash
documatic serve ./my_package
```

Open http://127.0.0.1:8321 in your browser.

## Configuration

Edit `documatic.toml` to customize:

```toml
[documatic]
source_path = "."
output_path = "./docs"
theme = "default"
include_private = false
include_dunder = false

[documatic.project]
name = "My Project"
version = "1.0.0"
description = "A cool Python package"
author = "Your Name"
url = "https://github.com/you/my-project"

[documatic.ignore]
patterns = ["tests/*", "migrations/*"]
```

## Python API

```python
from documatic import build, serve, init

# Build documentation
output_dir = build(source_path="./my_package", output_path="./docs")

# Start live preview server
serve(source_path="./my_package", port=8321)

# Initialize config file
config_path = init(path=".", force=False)
```

## Development

```bash
# Clone the repo
git clone https://github.com/nira/documatic.git
cd documatic

# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Lint
ruff check .
mypy .
```

## License

MIT