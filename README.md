# Olympus Arena

> Plataforma SaaS completa para criação, gerenciamento e acompanhamento de torneios esportivos e digitais com lógica automática, ranking em tempo real e integração de pagamentos.

---

## Acesso ao Projeto

**O Olympus Arena está hospedado e disponível em produção:**

**[https://projetofinalra-1p.onrender.com/](https://projetofinalra-1p.onrender.com/)**

A plataforma está rodando em tempo real. Acesse, crie uma conta e teste todos os recursos!

---

## Visão Geral

**Olympus Arena** é uma solução web moderna que centraliza todas as etapas da organização de um campeonato em um único sistema. Elimina a necessidade de planilhas, grupos de mensagens e anotações manuais—tudo é automatizado, visual e profissional.

### Por que Olympus Arena?

- **Automático**: chaveamento, cálculo de pontos e avanço de fase sem intervenção manual
- **Tempo real**: ranking e resultados atualizados instantaneamente
- **Seguro**: controle de permissões, autenticação Google e pagamentos via Stripe
- **Responsivo**: interface web completa, desktop e mobile
- **Monetizável**: planos Free/Pro com recursos escalonados

---

## Funcionalidades Principais

> **Status:** Lógica do torneio implementada — nota 7/10

### Gerenciamento de Torneios
- Criação de torneios com configuração flexível de formato e regras
- Cadastro de jogadores com níveis (seed) automático
- Geração inteligente de confrontos baseada em seed
- Registro de placares, vitórias e empates
- Definição automática de vencedores com desempate

### Três Formatos Suportados
1. **Mata-mata** — eliminação simples ou dupla (best-of-1 ou ida/volta)
2. **Grupos** — fase de grupos + mata-mata com desempate automático
3. **Eliminação Dupla** — losers bracket com oportunidade de volta

### Lógica Avançada
- Cálculo automático de pontos e classificação
- Critérios de desempate (saldo de gols, vitórias, confronto direto)
- Avanço automático de fase
- Identificação e notificação do campeão final
- Suporte a W.O. (desistência automática)
- Geração de 3º lugar em mata-mata

### Resultados e Visualização
- Ranking ao vivo atualizado em tempo real
- Bracket/chaveamento visual
- Link público compartilhável de cada torneio
- Histórico completo de todas as fases
- Exportação de classificação em CSV

---

## Recursos Extras

### Autenticação e Permissões
- Login com Google OAuth 2.0
- Login por email/senha local
- Gerenciamento de cargos: admin, organizador, árbitro, visualizador
- Painel de administração para gerenciar usuários
- Exclusão de conta com backup de torneios

### Comunicação
- Notificações automáticas por email (inscrição, campeão)
- Suporte a SMTP customizado
- Templates de email profissionais

### Monetização
- Planos Free e Pro com limite de jogadores
- Integração Stripe (checkout, portal de billing)
- Gating de recursos por plano
- Exportação CSV exclusiva para plano Pro

### Infraestrutura
- Banco de dados SQLite persistente
- Hospedagem em Render com Flask e Gunicorn (https://projetofinalra-1p.onrender.com/)
- Variáveis de ambiente seguras via dashboard Render
- Suporte a DATABASE_PATH para discos persistentes
- Auto-deploy em cada push para a branch main

---

## Live Demo

Acesse o Olympus Arena em produção, hospedado no Render:

**https://projetofinalra-1p.onrender.com/**

Faça login com Google ou crie uma conta local para explorar a plataforma completa.

---

## Quick Start

### 1. Clonar e Instalar

```bash
git clone https://github.com/andremv1808-hue/ProjetoFinalRA-1P.git
cd ProjetoFinalRA-1P
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configurar Variáveis de Ambiente

```bash
cp .env.exemplo .env
```

Edite `.env` com valores mínimos:

```env
SECRET_KEY=seu-token-seguro-aqui
GOOGLE_CLIENT_ID=seu-client-id
GOOGLE_CLIENT_SECRET=seu-client-secret
```

### 3. Rodar em Desenvolvimento

```bash
python run.py
# Acesse http://127.0.0.1:5000
```

### 4. Rodar Testes

```bash
pytest tests/ -v
```

---

## Configuração

### Google OAuth

A autenticação com Google é opcional mas recomendada.

1. Acesse [Google Cloud Console](https://console.cloud.google.com)
2. Crie um novo projeto e ative **Google+ API**
3. Crie um **credencial > OAuth 2.0 > Aplicativo da Web**
4. Adicione URIs de redirecionamento:
   - Local: `http://127.0.0.1:5000/login/google/callback`
   - Produção: `https://seu-dominio.com/auth/google/callback`
5. Copie Client ID e Secret para `.env`

```env
GOOGLE_CLIENT_ID=xxxx.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=GOCSPX-xxxx
GOOGLE_REDIRECT_URI=https://seu-dominio.com/auth/google/callback
```

### Stripe (Pagamentos)

O suporte a planos Pro/pagamentos é opcional.

1. Crie conta em [stripe.com](https://stripe.com)
2. Gere uma chave API em modo teste
3. Configure as chaves e um Price ID no `.env`:

```env
STRIPE_SECRET_KEY=sk_test_xxxx
STRIPE_PUBLISHABLE_KEY=pk_test_xxxx
STRIPE_PRICE_ID_PRO=price_xxxx
```

4. Em desenvolvimento, teste com cartão: `4242 4242 4242 4242`

Para webhooks locais:

```bash
stripe listen --forward-to 127.0.0.1:5000/webhook/stripe
# Copie o signing secret para STRIPE_WEBHOOK_SECRET no .env
```

### Notificações por Email (SMTP)

As notificações são opcionais. Sem configuração, o sistema ignora silenciosamente.

```env
SMTP_HOST=smtp.seuservidor.com
SMTP_PORT=587
SMTP_USER=seu-email@exemplo.com
SMTP_PASSWORD=sua-senha-de-app
SMTP_FROM=noreply@exemplo.com
SMTP_USE_TLS=true
```

Exemplo com Gmail:
- Use uma [Senha de Aplicativo](https://myaccount.google.com/apppasswords) (não senha comum)
- `SMTP_HOST=smtp.gmail.com`
- `SMTP_PORT=587`

### Variáveis de Ambiente Completas

| Variável | Obrigatória | Padrão | Descrição |
|----------|-------------|--------|-----------|
| `SECRET_KEY` | Sim | — | Chave de sessão Flask (gere com `secrets.token_hex(32)`) |
| `DATABASE_PATH` | Não | `./database.db` | Caminho do banco SQLite (ex: disco persistente no Render) |
| `GOOGLE_CLIENT_ID` | Não | — | Client ID do Google OAuth |
| `GOOGLE_CLIENT_SECRET` | Não | — | Client Secret do Google OAuth |
| `GOOGLE_REDIRECT_URI` | Não | `http://127.0.0.1:5000/login/google/callback` | URI de callback (HTTPS em produção) |
| `PREFERRED_URL_SCHEME` | Não | `https` | `https` em produção, `http` em dev |
| `SESSION_COOKIE_SECURE` | Não | `false` | `true` em produção (requer HTTPS) |
| `STRIPE_SECRET_KEY` | Não | — | Chave secreta Stripe |
| `STRIPE_PUBLISHABLE_KEY` | Não | — | Chave pública Stripe |
| `STRIPE_PRICE_ID_PRO` | Não | — | ID do Price Pro no Stripe |
| `STRIPE_WEBHOOK_SECRET` | Não | — | Secret de webhook Stripe |
| `SMTP_HOST` | Não | — | Servidor SMTP |
| `SMTP_PORT` | Não | `587` | Porta SMTP |
| `SMTP_USER` | Não | — | Email para SMTP |
| `SMTP_PASSWORD` | Não | — | Senha/token SMTP |
| `SMTP_FROM` | Não | `SMTP_USER` | Email de origem |
| `SMTP_USE_TLS` | Não | `true` | Usar TLS em SMTP |

---

## Arquitetura

Olympus Arena é dividido em **4 módulos independentes**:

### Módulo 1: Banco de Dados & APIs
**Responsável:** André Marschal Vieira

- Estrutura de dados (torneios, jogadores, partidas, ranking)
- Índices otimizados para queries frequentes
- Migrations e schema evolution

**Arquivos:**
- `app/utils/database.py` — SQLite setup, migrations, criação de tabelas

### Módulo 2: Lógica do Torneio ⭐
**Responsável:** João Pedro Pires (este projeto)

- Algoritmos de chaveamento (seed-based, grupos, eliminação dupla)
- Cálculo de pontos e ranking
- Desempates (saldo de gols, vitórias, H2H)
- Avanço automático de fase

**Arquivos:**
- `app/utils/gerenciador_torneio.py` — orquestração principal
- `app/utils/gerenciador_partidas.py` — resultados e pontuação
- `main.py` — CLI para operações batch

### Módulo 3: Interface & Frontend
**Responsável:** Letícia Beatriz

- Páginas HTML/Jinja2
- Styling (CSS Poppins, tema dark)
- Interatividade básica (modais, dropdowns)
- Responsividade mobile

**Arquivos:**
- `app/templates/` — HTML templates
- `app/static/css/` — estilos

### Módulo 4: Autenticação & Segurança
**Responsável:** Eduardo Yonegura

- Google OAuth 2.0 (Authlib)
- Gerenciamento de sessões
- Controle de permissões por role
- Exclusão de conta

**Arquivos:**
- `app/auth.py` — rotas de login/logout
- `app/utils/usuarios.py` — CRUD de usuários, roles

### Fluxo de Dados

```
Cliente (Browser)
    ↓
  Flask (app/routes.py, app/auth.py)
    ↓
  Lógica (app/utils/gerenciador_torneio.py)
    ↓
  SQLite (database.db)
```

---

## 🛠️ Stack Técnico

| Camada | Tecnologia |
|--------|-----------|
| **Backend** | Python 3.10+, Flask 3.0+ |
| **Banco de Dados** | SQLite3 |
| **Autenticação** | Google OAuth 2.0 (Authlib) |
| **Pagamentos** | Stripe API |
| **Email** | SMTP nativo |
| **Frontend** | HTML5, CSS3, Jinja2 |
| **Hospedagem** | Render (Cloud PaaS) |
| **Server** | Gunicorn + Render Web Service |
| **URL Produção** | https://projetofinalra-1p.onrender.com |
| **Testing** | pytest 8.0+ |

### Dependências Principais

```
flask>=3.0.0          # Web framework
authlib>=1.6.0        # OAuth 2.0
python-dotenv>=1.0.0  # Variáveis de ambiente
requests>=2.32.0      # HTTP client
stripe>=7.0.0         # Payment processing
pytest>=8.0.0         # Testing
gunicorn>=21.2.0      # WSGI server
```

---

## Equipe

| Nome | GitHub | Módulo | Responsabilidade |
|------|--------|--------|------------------|
| André Marschal | `andremv1808-hue` | 1 | Banco de Dados, APIs, Schema |
| João Pedro Pires | `jpiresantunes29-dotcom` | 2 | Lógica de Torneio, Algoritmos |
| Letícia Beatriz | — | 3 | Interface, Frontend, UX/UI |
| Eduardo Yonegura | `eduardoyone` | 4 | Autenticação, Permissões, Segurança |

---

## Licença e Uso

Este projeto é parte de um trabalho acadêmico (Engenharia de Software). 

**Para uso comercial/SaaS:** Entre em contato com a equipe.

---

## Como Contribuir

1. Faça um fork do repositório
2. Crie uma branch para sua feature (`git checkout -b feature/X`)
3. Commit com mensagem descritiva (`git commit -m "feat: descrição"`)
4. Push para a branch (`git push origin feature/X`)
5. Abra um Pull Request

### Padrões de Commit

- `feat:` nova funcionalidade
- `fix:` correção de bug
- `refactor:` refatoração de código
- `docs:` documentação
- `test:` testes
- `chore:` build, CI, dependências

### Testes

Sempre rode os testes antes de submeter:

```bash
pytest tests/ -v --tb=short
```

---

## Suporte e Issues

Encontrou um bug? Abra uma issue descrevendo:
- O que você esperava
- O que aconteceu
- Passos para reproduzir
- Configuração (SO, navegador, Python version)

---

## Status do Projeto

| Módulo | Status | Nota | Observações |
|--------|--------|------|-------------|
| 1 - BD | Completo | 10/10 | Schema robusto, migrations |
| 2 - Lógica | Implementado | 7/10 | Três formatos, desempates, avanço automático |
| 3 - Interface | Implementada | — | Responsiva, tema dark profissional |
| 4 - Auth | Implementado | — | Google OAuth + senha local + roles |
| Pagamentos | Stripe | — | Free/Pro funcionando |
| Emails | SMTP | — | Notificações automáticas |

---

## Hospedagem em Produção

**Plataforma:** Render

A aplicação está hospedada no Render com:
- Servidor Flask + Gunicorn
- Banco SQLite persistente
- Deploy automático via Git
- HTTPS com certificado SSL
- Variáveis de ambiente seguras

**Status:** Online e funcionando

Acesse em: https://projetofinalra-1p.onrender.com/

---

## Links Úteis

- **Site em Produção:** https://projetofinalra-1p.onrender.com/
- **Repositório Compartilhado:** https://github.com/andremv1808-hue/ProjetoFinalRA-1P
- **Repositório Pessoal:** https://github.com/jpiresantunes29-dotcom/ProjetoFinalRA-1P
- **Google Cloud:** https://console.cloud.google.com
- **Stripe Dashboard:** https://dashboard.stripe.com
- **Render Dashboard:** https://render.com

---

## Contato

Dúvidas? Envie um email ou abra uma issue no GitHub.

---

**Olympus Arena** — Transformando a organização de torneios desde 2025. 🏆
