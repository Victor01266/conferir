# Arquitetura do Conferir

## Fluxo da conferência

1. A interface recebe um XML e o servidor valida tamanho e estrutura dos campos usados pela demonstração.
2. O servidor consulta o pedido e os recebimentos no serviço de ERP fictício, acessível somente pela interface local e protegido por token temporário.
3. O mecanismo compara fornecedor, produtos, unidades, quantidades, preços e subtotais, produzindo alertas e evidências.
4. Para código desconhecido, a busca textual pode sugerir um material. A pessoa revisora pode solicitar uma investigação adicional ao Ollama e confirmar o vínculo.
5. A pessoa revisora registra a decisão. Na aprovação, os dados do pedido são consultados novamente e o saldo aprovado nesta instalação é verificado dentro de uma transação.

```mermaid
sequenceDiagram
    actor R as Pessoa revisora
    participant W as Interface / Flask
    participant E as ERP simulado
    participant M as Motor de regras
    participant I as Busca ou Ollama
    participant D as SQLite
    R->>W: Envia XML
    W->>M: Valida e interpreta a nota
    W->>E: Consulta pedido e recebimentos
    E-->>W: Retorna dados fictícios
    W->>M: Compara os documentos
    M-->>W: Retorna evidências e alertas
    opt Produto desconhecido
        W->>I: Solicita sugestão
        I-->>W: Sugestão ou ausência de equivalente
        R->>W: Confirma vínculo
    end
    R->>W: Revisa e registra decisão
    W->>E: Reconsulta antes de aprovar
    W->>D: Verifica saldo e registra histórico
    W-->>R: Mostra resultado
```

## Proteções implementadas

O servidor escuta apenas `127.0.0.1`. O código de acesso e os segredos da sessão são gerados a cada execução; o acesso exige sessão, formulários incluem proteção CSRF e o número de tentativas é limitado durante a execução. O parser restringe entidades XML e rejeita campos essenciais ambíguos. A resposta da IA é limitada às opções do pedido e depende de confirmação humana.

O mapeamento completo ao OWASP Top 10 está em [SECURITY.md](../SECURITY.md). Essas medidas não constituem certificação nem auditoria independente. O serviço foi feito para demonstração local e não deve ser exposto diretamente na internet ou em rede corporativa.

## Persistência e restrições

O SQLite mantém casos, evidências e histórico na máquina local. A versão do caso evita que uma revisão antiga sobrescreva alterações mais recentes. O saldo considera exclusivamente notas aprovadas nesta instalação; não considera lançamentos externos nem cancelamentos. As tabelas existentes não possuem restrições de chave estrangeira no esquema.

Os dados dos pedidos e os XMLs de exemplo são sintéticos. O sistema não verifica assinatura, autorização fiscal ou o esquema oficial da NF-e e não substitui um processo fiscal ou financeiro de produção.
