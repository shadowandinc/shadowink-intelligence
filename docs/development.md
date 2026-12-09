# Desenvolvimento — v0.1.0

## Execução local
Python 3.11 ou superior, sem dependências externas.
```sh
python -m shadowink examples/catalog.json
python -m unittest discover -s tests
```

## Fluxo implementado
```mermaid
flowchart LR
 A[JSON local] --> B[Validação]
 B --> C[Filtro de disponibilidade]
 C --> D[Planejador determinístico]
 D --> E[JSON pendente de revisão]
```

O catálogo de exemplo é fictício. O planejador ainda não usa LLM, não gera vídeo e não publica. A ordenação por ID é provisória, não uma previsão de vendas.

## Próxima entrega
Adaptador de catálogo da loja com dados verificáveis, atualização incremental e identificação de produtos. Confirmar plataforma e API antes de implementar autenticação.
