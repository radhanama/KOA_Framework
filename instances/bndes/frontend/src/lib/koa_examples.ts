export const EXAMPLE_CASE_NAME = "Classificação de Contratos - BNDES Cibersegurança";

export const EXAMPLE_USER_INFORMATION_NEEDS = `Dentro da governança de riscos do BNDES, risco operacional é um conceito mais amplo que se refere à possibilidade de perdas decorrentes de falhas, inadequações ou eventos externos que afetem processos, pessoas, sistemas ou controles internos.

Definição de Risco à Segurança da Informação: potencial de violação da integridade, confidencialidade, disponibilidade ou autenticidade da informação de propriedade ou custodiada pelo Sistema BNDES em decorrência da exploração de uma ou mais vulnerabilidades de um ativo de informação ou de um conjunto de tais ativos, por parte de uma ou mais ameaças, com impacto negativo às Empresas do Sistema BNDES. Esta definição inclui o risco cibernético, que é o risco à segurança da informação que envolve ativo de tecnologia da informação.

O BNDES classifica como relevante todo serviço que manipula informação sensível ou que suporta seus sistemas principais - aqueles imprescindíveis para continuidade de processo crítico, ou seja, aquele definido como de recuperação urgente de acordo com a metodologia de gestão de continuidade de negócios.

Resumidamente, informação sensível para o BNDES são informações classificadas em grau de sigilo como "confidenciais", dados pessoais sensíveis nos termos da LGPD, dados financeiros de clientes e de empregados, dados de projetos de clientes, estratégias de investimento, classificação de risco de clientes, informações que possam afetar a segurança do Sistema Financeiro Nacional e informações tratadas pelos sistemas principais.

A criticidade dos prestadores pode ser graduada da seguinte forma:

CRITICIDADE BAIXA – Suporte sem acesso a ativos críticos
Dados: apenas dados públicos ou administrativos. Sistemas: nenhum ou somente leitura. Infraestrutura: não hospeda, não opera. Credenciais: não recebe contas privilegiadas. Continuidade: não afeta serviços essenciais.
Exemplos: design gráfico, limpeza, eventos, consultorias conceituais.

CRITICIDADE MÉDIA – Acesso operacional limitado
Dados: dados internos, mas não sensíveis. Sistemas: acesso operacional restrito. Infraestrutura: não hospeda produção. Credenciais: sem privilégio. Continuidade: impacto local e reversível.
Exemplos: service desk N1, treinamento, BI sem dados pessoais, consultoria técnica.

CRITICIDADE ALTA – Acesso direto a dados sensíveis ou sistemas críticos
Dados: dados pessoais, financeiros, estratégicos. Sistemas: opera sistemas de negócio. Infraestrutura: opera produção. Credenciais: pode receber acessos elevados. Continuidade: pode interromper serviços críticos.
Exemplos: fábricas de software, RH, contabilidade, CRM, ERP, datacenter, colocation.

CRITICIDADE CRÍTICA – Herdeiro direto do risco cibernético institucional
Hospeda sistemas/dados: sim. Opera identidade, redes ou segurança: sim. Detém chaves, logs, backups: sim. Processa dados sensíveis em escala: sim. Impacto sistêmico: sim.
Exemplos: cloud, IAM, SOC, MSSP, backup, DR, AD as a Service, core banking, data lake.

Perguntas que precisam ser respondidas para classificação do contrato:
1. O prestador de serviço terá acesso a informações sensíveis (dados pessoais, informações sigilosas)?
2. O serviço a ser prestado suporta algum processo crítico do Banco ou envolve acesso a sistemas principais de TI?
3. Haverá colaboradores/mão de obra alocada no BNDES com acesso a ativos de TI do Banco?
4. A contratação envolve acesso administrativo a recursos de TI do Banco?
5. A contratação envolve o acesso físico de colaboradores a instalações do Banco?`;

export const EXAMPLE_DECISION_POLICIES = `Política de classificação conservadora: em caso de critérios underspecified (não confirmados nem negados pelo contrato), assumir o nível de criticidade mais elevado possível.

Política de priorização: contratos com criticidade_alta ou criticidade_critica devem ser priorizados para monitoração imediata no próximo ciclo orçamentário.

Política de revisão: contratos com criticidade_media devem ser reavaliados quando houver atualização de escopo ou renovação contratual.

Política de evidência: a classificação deve ser suportada por evidências explícitas nas cláusulas do contrato; inferências indiretas devem ser marcadas como underspecified.`;
