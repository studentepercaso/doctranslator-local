"""
Estrattori di contenuto da vari formati
"""
from .pdf_extractor import PDFExtractor
from .docx_extractor import DOCXExtractor
from .pptx_extractor import PPTXExtractor

__all__ = ['PDFExtractor', 'DOCXExtractor', 'PPTXExtractor']

