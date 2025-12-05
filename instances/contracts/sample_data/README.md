# Sample Data - Contracts Instance

Este diretório contém dados de exemplo para a instância de contratos do KOA Framework.

## Estrutura de Arquivos

### Contratos de Exemplo

- **048_2022_ETL.txt** - Contrato de prestação de serviços de ETL
  - Valor: R$ 150.000,00
  - Vigência: 12 meses (01/01/2022 - 31/12/2022)
  - Objeto: Integração SAP ↔ Salesforce

- **195_2022_SQL_SERVER.txt** - Licenciamento SQL Server
  - Valor: R$ 280.000,00
  - Vigência: 24 meses (15/03/2022 - 14/03/2024)
  - Objeto: 10 licenças SQL Server Enterprise

- **225_2024_AWS.txt** - Serviços de Cloud AWS
  - Valor estimado: R$ 500.000,00/ano
  - Vigência: 36 meses (01/02/2024 - 31/01/2027)
  - Objeto: Infraestrutura em nuvem (EC2, RDS, S3, CloudFront)

- **278_2023_ORACLE.txt** - Database Oracle
  - Valor: R$ 450.000,00
  - Vigência: 36 meses (10/05/2023 - 09/05/2026)
  - Objeto: Oracle Database 19c Enterprise + consultoria

### Perguntas de Competência

- **KOA_user_information_needs.txt** - 30 perguntas de competência
  - Informações básicas (valor, datas, partes)
  - Objeto e escopo
  - Aspectos financeiros
  - Obrigações e responsabilidades
  - Aspectos legais e compliance
  - SLA e qualidade
  - Garantias e seguros

## Uso

Os arquivos deste diretório são copiados automaticamente pelo script `run_pipeline.py`:

```python
# No arquivo run_pipeline.py
def create_sample_data():
    """Cria dados de exemplo para demonstração carregando contratos dos arquivos TXT"""
    
    # Diretório com os dados de exemplo
    sample_data_dir = Path(__file__).parent / "sample_data"
    
    # Arquivos são copiados para data/contratos/
    ...
```

## Como Adicionar Novos Contratos

1. Crie um arquivo TXT neste diretório
2. Use o formato estruturado dos exemplos:
   ```
   CONTRATO XXX/YYYY - TÍTULO
   
   CONTRATANTE: Nome da Empresa
   CNPJ: XX.XXX.XXX/XXXX-XX
   
   CONTRATADA: Nome do Fornecedor
   CNPJ: XX.XXX.XXX/XXXX-XX
   
   OBJETO: Descrição do objeto
   
   VALOR TOTAL: R$ XX.XXX,XX
   
   FORMA DE PAGAMENTO: Detalhes
   
   PRAZO DE VIGÊNCIA: X meses
   
   DATA DE INÍCIO: DD/MM/YYYY
   DATA DE TÉRMINO: DD/MM/YYYY
   
   CLÁUSULAS:
   
   CLÁUSULA PRIMEIRA - TÍTULO
   Conteúdo...
   ```

3. Adicione o arquivo ao dicionário `contract_files` em `run_pipeline.py`:
   ```python
   contract_files = {
       "048_2022_ETL.txt": "contrato_048_2022_ETL.txt",
       "195_2022_SQL_SERVER.txt": "contrato_195_2022_SQL_SERVER.txt",
       "225_2024_AWS.txt": "contrato_225_2024_AWS.txt",
       "278_2023_ORACLE.txt": "contrato_278_2023_ORACLE.txt",
       "seu_novo_contrato.txt": "contrato_novo.txt",  # ADICIONE AQUI
   }
   ```

## Observações

- Os contratos seguem padrões brasileiros (CNPJ, datas DD/MM/YYYY, R$)
- As perguntas de competência cobrem os principais aspectos de contratos
- Os dados são fictícios e para fins de demonstração
