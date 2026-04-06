# Eric Leao v2 Frontend

Este frontend preserva a interface da Eric Leao dentro da pasta `v2 Eric Leao/frontend`.

## Integracao atual

- o frontend fala com a API da `v2` por padrao
- a UI usa uma unica base de API: `VITE_V2_API_BASE_URL`
- rotas auxiliares e pipelines passam pelo backend da `v2`

## Variaveis de ambiente

Crie um `.env` com base em `.env.example`:

```bash
VITE_V2_API_BASE_URL=http://localhost:8001
```
