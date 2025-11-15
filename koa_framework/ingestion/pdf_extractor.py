import os
from typing import Dict, Tuple, List


class PdfToTextExtractor:
    """Converte arquivos PDF em arquivos .txt pré-processados para onboarding.

    Inspirado em `poc/KnowOntoAsk_BNDES_ContratosTI_Gemini_v2.ipynb` (função pdf_to_text).
    """

    def __init__(self, input_dir: str, output_dir: str, files_config: Dict[str, Tuple[int, int, int]]):
        self.input_dir = input_dir
        self.output_dir = output_dir
        self.files_config = files_config

    def extract_all(self) -> List[str]:
        """Converte todos os PDFs configurados em .txt e devolve a lista de caminhos gerados.

        Esta função assume que as dependências de leitura de PDF (por exemplo PyMuPDF via
        langchain_community.document_loaders.PyMuPDFLoader) estão instaladas no ambiente.
        """
        from langchain_community.document_loaders import PyMuPDFLoader

        os.makedirs(self.output_dir, exist_ok=True)

        generated_files: List[str] = []

        for documento, (indice_inicial, indice_final, num_pags) in self.files_config.items():
            loader = PyMuPDFLoader(os.path.join(self.input_dir, documento))
            data = loader.load()

            txt_path = os.path.join(self.output_dir, f"{os.path.splitext(documento)[0]}.txt")
            with open(txt_path, "w", encoding="utf-8") as f:
                n = 0
                for page in data:
                    if n <= num_pags:
                        pagina_formatada = "".join(
                            page.page_content.split("\n")[indice_inicial:indice_final]
                        )
                        f.write(pagina_formatada)
                    else:
                        break
                    n += 1

            generated_files.append(txt_path)

        return generated_files
