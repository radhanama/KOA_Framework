# Guia de Instalação e Setup - Framework KOA

## Pré-requisitos

- Python 3.8 ou superior
- pip (gerenciador de pacotes Python)
- SWI-Prolog (para o PrologEngine)
- Conta Google Cloud com API Gemini habilitada

---

## 1. Instalar SWI-Prolog

### Ubuntu/Debian:
```bash
sudo apt-get update
sudo apt-get install swi-prolog
```

### macOS:
```bash
brew install swi-prolog
```

### Windows:
Baixe o instalador em: https://www.swi-prolog.org/download/stable

---

## 2. Criar Ambiente Virtual (Recomendado)

```bash
# Navegar para o diretório do projeto
cd /home/radha/Projects/POCF

# Criar ambiente virtual
python -m venv venv

# Ativar ambiente virtual
# Linux/macOS:
source venv/bin/activate

# Windows:
venv\Scripts\activate
```

---

## 3. Instalar o Framework via `pip`

Agora que o projeto possui um `pyproject.toml`, você pode instalá-lo diretamente a partir do repositório git usando o `pip` padrão (isso também instala as dependências automaticamente):

```bash
# Substitua <USUARIO>/<REPO> pelo local onde o repositório está hospedado
pip install "koa-framework @ git+https://github.com/<USUARIO>/<REPO>.git"
```

Durante o desenvolvimento local você também pode instalar em modo editável:

```bash
pip install -e .
```

### Dependências que serão instaladas automaticamente

- google-generativeai (Gemini LLM)
- langchain (framework LLM)
- langchain-openai e langchain-community (ecossistema LangChain)
- pymupdf (extração de PDF)
- chromadb (vector store)
- tiktoken (tokenização)
- pyswip (binding Python-Prolog)
- pathlib2 (compatibilidade com versões antigas do Python)

---

## 4. Configurar API Key do Google Gemini

### Obter a API Key:
1. Acesse: https://makersuite.google.com/app/apikey
2. Crie ou selecione um projeto
3. Gere uma nova API key

### Configurar a variável de ambiente:

#### Linux/macOS (temporário - sessão atual):
```bash
export GOOGLE_API_KEY='sua-chave-api-aqui'
```

#### Linux/macOS (permanente):
```bash
# Adicionar ao ~/.bashrc ou ~/.zshrc:
echo 'export GOOGLE_API_KEY="sua-chave-api-aqui"' >> ~/.bashrc
source ~/.bashrc
```

#### Windows (temporário - sessão atual):
```cmd
set GOOGLE_API_KEY=sua-chave-api-aqui
```

#### Windows (permanente):
```cmd
setx GOOGLE_API_KEY "sua-chave-api-aqui"
```

---

## 5. Verificar Instalação

```bash
# Testar import do framework
python -c "import koa_framework; print('✅ Framework importado com sucesso')"

# Testar config
python -c "from koa_framework import settings; print(f'✅ Modelo: {settings.DEFAULT_MODEL}')"

# Testar SWI-Prolog
python -c "from pyswip import Prolog; p = Prolog(); print('✅ SWI-Prolog funcionando')"
```

---

## 6. Executar Demos

```bash
# Demo básico (ajustar paths conforme necessário)
python koa_framework/demo_pipeline.py

# Demo completo end-to-end
python koa_framework/demo_end_to_end.py
```

**Nota:** Os demos podem precisar de ajustes nos caminhos de arquivos dependendo da sua estrutura de diretórios.

---

## 7. Uso Programático

### Exemplo mínimo:

```python
import os
from koa_framework import OntologyGenerationAgent

# Configurar API key
os.environ["GOOGLE_API_KEY"] = "sua-chave-aqui"

# Gerar ontologia a partir de texto
agent = OntologyGenerationAgent()
prolog_code = agent.generate_from_text("""
    Contrato 048/2022 entre BNDES e TGV Tecnologia.
    Valor: R$ 1.000.000,00. Prazo: 12 meses.
""")

print(prolog_code)
```

---

## 8. Estrutura de Diretórios Recomendada

Para usar o framework em seus projetos:

```
seu_projeto/
├── contratos_pdfs/          # PDFs de entrada
├── contratos_txt/           # Textos extraídos
├── ontologias_prolog/       # Ontologias .pl geradas
├── competency_questions.txt # Perguntas de competência
└── seu_script.py           # Seu código usando o framework
```

---

## 9. Troubleshooting

### Erro: "ModuleNotFoundError: No module named 'google.generativeai'"
**Solução:** Instale as dependências:
```bash
pip install -r requirements.txt
```

### Erro: "SWI-Prolog not found"
**Solução:** Instale o SWI-Prolog (veja seção 1)

### Erro: "ValueError: Environment variable 'GOOGLE_API_KEY' must be set"
**Solução:** Configure a variável de ambiente (veja seção 4)

### Erro: "ImportError: cannot import name 'SemanticRefinementAgent'"
**Solução:** Verifique que o arquivo existe em:
```bash
ls koa_framework/onboarding/semantic_refinement.py
```

### PySwip não encontra SWI-Prolog no macOS
**Solução:** Configure a variável SWI_HOME_DIR:
```bash
export SWI_HOME_DIR=/opt/homebrew/Cellar/swi-prolog/<version>/libexec/lib/swipl
```

---

## 10. Próximos Passos

Após a instalação:

1. ✅ Leia o README do framework: `koa_framework/README.md`
2. ✅ Consulte a documentação conceitual: `framework_documentation.md`
3. ✅ Veja a especificação técnica: `koa_framework_technical_spec.md`
4. ✅ Explore os notebooks de referência em `notebooks/` e `poc/`
5. ✅ Execute os scripts de demo para ver o framework em ação

---

## Suporte

Para questões sobre:
- **Framework:** Consulte `koa_framework/README.md` e `CHANGELOG_FRAMEWORK.md`
- **Conceitos:** Leia `framework_documentation.md`
- **API Gemini:** https://ai.google.dev/docs
- **PySwip:** https://github.com/yuce/pyswip
- **SWI-Prolog:** https://www.swi-prolog.org/

---

**Última atualização:** 15 de novembro de 2025
