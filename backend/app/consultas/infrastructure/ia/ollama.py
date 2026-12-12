"""Compatibilidad temporal para imports anteriores del extractor clínico."""
from app.consultas.application.ports.extractor_clinico import ErrorExtractor
from app.consultas.infrastructure.ia.extractor.ollama_extractor import OllamaExtractorClinico

OllamaExtractor = OllamaExtractorClinico

__all__ = ['ErrorExtractor', 'OllamaExtractor']
