"""Tests for the DocumaticConfig dataclass and configuration loading."""

import tempfile
from pathlib import Path

import pytest

from documatic.utils.config import DocumaticConfig, create_default_config, load_config


class TestDocumaticConfig:
    """Tests for the DocumaticConfig dataclass."""

    def test_default_values(self):
        cfg = DocumaticConfig()
        assert cfg.source_path == "."
        assert cfg.output_path == "./docs"
        assert cfg.theme == "default"
        assert cfg.include_private is False
        assert cfg.include_dunder is False
        assert cfg.ignore_patterns == []

    def test_custom_values(self):
        cfg = DocumaticConfig(
            source_path="/path/to/pkg",
            output_path="/path/to/docs",
            theme="dark",
            include_private=True,
        )
        assert cfg.source_path == "/path/to/pkg"
        assert cfg.output_path == "/path/to/docs"
        assert cfg.theme == "dark"
        assert cfg.include_private is True

    def test_source_property(self):
        cfg = DocumaticConfig(source_path="my_package")
        assert isinstance(cfg.source, Path)

    def test_output_property(self):
        cfg = DocumaticConfig(output_path="docs")
        assert isinstance(cfg.output, Path)


class TestLoadConfig:
    """Tests for loading config from TOML files."""

    def test_load_valid_config(self, tmp_path):
        config_file = tmp_path / "documatic.toml"
        config_file.write_text(
            '[documatic]\nsource_path = "src"\noutput_path = "site"\ntheme = "dark"\n'
            'include_private = true\n\n'
            '[documatic.project]\nname = "TestProject"\nversion = "1.0.0"\n'
        )
        cfg = load_config(str(config_file))
        assert cfg.source_path == "src"
        assert cfg.output_path == "site"
        assert cfg.theme == "dark"
        assert cfg.include_private is True
        assert cfg.project_name == "TestProject"
        assert cfg.project_version == "1.0.0"

    def test_load_missing_config(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            load_config(str(tmp_path / "nonexistent.toml"))

    def test_load_config_with_ignore_patterns(self, tmp_path):
        config_file = tmp_path / "documatic.toml"
        config_file.write_text(
            '[documatic]\nsource_path = "."\n\n'
            '[documatic.ignore]\npatterns = ["tests/*", "migrations/*"]\n'
        )
        cfg = load_config(str(config_file))
        assert "tests/*" in cfg.ignore_patterns
        assert "migrations/*" in cfg.ignore_patterns


class TestCreateDefaultConfig:
    """Tests for creating default config files."""

    def test_create_default_config(self, tmp_path):
        config_path = create_default_config(str(tmp_path))
        assert Path(config_path).exists()
        assert Path(config_path).name == "documatic.toml"

    def test_create_default_config_already_exists(self, tmp_path):
        create_default_config(str(tmp_path))
        with pytest.raises(FileExistsError):
            create_default_config(str(tmp_path), force=False)

    def test_create_default_config_force(self, tmp_path):
        create_default_config(str(tmp_path))
        # Should not raise with force=True
        config_path = create_default_config(str(tmp_path), force=True)
        assert Path(config_path).exists()