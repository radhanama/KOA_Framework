from app.features.multiple_data_sources.data_source_adapters.directory_source import DirectorySourceAdapter
from app.features.multiple_data_sources.data_source_adapters.txt_source import TxtSourceAdapter


def __getattr__(name: str):
    if name == "PdfSourceAdapter":
        from app.features.multiple_data_sources.data_source_adapters.pdf_source import PdfSourceAdapter
        return PdfSourceAdapter
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["DirectorySourceAdapter", "PdfSourceAdapter", "TxtSourceAdapter"]
