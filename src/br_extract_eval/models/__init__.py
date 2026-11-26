"""Camada genérica de modelos: a avaliação só conhece ExtractionModel."""

from .base import ExtractionModel, ExtractionResult, ModelConfig, Price
from .config import ConfigError, MissingApiKeyError, build_model, load_configs, load_model
from .registry import UnknownProviderError, providers, register

__all__ = [
    "ConfigError",
    "ExtractionModel",
    "ExtractionResult",
    "MissingApiKeyError",
    "ModelConfig",
    "Price",
    "UnknownProviderError",
    "build_model",
    "load_configs",
    "load_model",
    "providers",
    "register",
]
