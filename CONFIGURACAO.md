# 🚀 Guia de Configuração — Olympus Arena

> Tudo o que você precisa saber para rodar o projeto em desenvolvimento e preparar para produção.

---

## ✅ Checklist de Configuração

### 1. **Ambiente Local**

```bash
# 1. Clone o repositório
git clone https://github.com/andremv1808-hue/ProjetoFinalRA-1P.git
cd ProjetoFinalRA-1P

# 2. Crie um ambiente virtual
python -m venv venv
source venv/Scripts/activate  # Windows: venv\Scripts\activate

# 3. Instale dependências
pip install -r requirements.txt

# 4. Copie o arquivo de exemplo
cp .env.exemplo .env
```

---

## 🔐 Google OAuth — OBRIGATÓRIO

### Passo 1: Gerar SECRET_KEY

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Copie o resultado e cole no `.env`:
```env
SECRET_KEY=<PASTE_HERE>
```

### Passo 2: Configurar Google Cloud Console

1. Acesse: https://console.cloud.google.com
2. Crie um novo projeto ou selecione um existente
3. Vá para **APIs & Services → Credentials**
4. Clique em **Create Credentials → OAuth 2.0 Client ID**
5. Escolha **Web application**
6. Em **Authorized redirect URIs**, adicione:
   - `http://127.0.0.1:5000/login/google/callback` (desenvolvimento)
   - `https://seu-dominio.com/login/google/callback` (produção)
7. Copie **Client ID** e **Client Secret**

### Passo 3: Atualizar .env

```env
GOOGLE_CLIENT_ID=<SEU_CLIENT_ID>
GOOGLE_CLIENT_SECRET=<SEU_CLIENT_SECRET>
```

### Passo 4: Definir níveis de permissão

```env
# Usuários com esses emails terão as roles especificadas
ADMIN_EMAILS=seu_email@gmail.com
ORGANIZADOR_EMAILS=organizador@exemplo.com
ARBITRO_EMAILS=arbitro@exemplo.com

# Qualquer outro email terá role: visualizador
```

---

## 💳 Stripe — OPCIONAL (MVP desativado)

### Status Atual
- ✅ Dependência instalada
- 🔒 Funcionalidade de teste preparada
- 📊 MVP: todos os usuários têm acesso **Pro** automaticamente

### Quando Ativar Stripe (Futuro)

1. Crie conta em: https://stripe.com
2. Gere as chaves em: **Developers → API keys**
3. Adicione ao `.env`:
   ```env
   STRIPE_SECRET_KEY=sk_test_...
   STRIPE_PUBLISHABLE_KEY=pk_test_...
   STRIPE_WEBHOOK_SECRET=whsec_...
   ```
4. Descomente a lógica de pagamento em `app/utils/planos.py`
5. Configure webhook: https://seu-app/webhook/stripe

**Para testes (modo de teste):**
- Cartão: `4242 4242 4242 4242`
- Validade: qualquer mês/ano futuro
- CVC: qualquer 3 dígitos

---

## 🚀 Rodando o Projeto

```bash
# Ativar ambiente virtual (se não estiver)
source venv/Scripts/activate  # Windows: venv\Scripts\activate

# Iniciar servidor
python run.py

# Acesse
http://127.0.0.1:5000
```

---

## 📊 Estrutura do Projeto

```
app/
├── auth.py                    ✅ Google OAuth + decorators
├── routes.py                  ✅ Endpoints principais
├── config.py                  ✅ Configurações (lê do .env)
├── extensions.py              ✅ Inicializa extensões (OAuth, DB)
│
├── utils/
│   ├── database.py           ✅ Conexão SQLite
│   ├── usuarios.py           ✅ CRUD de usuários
│   ├── autorizacao.py        ✅ Verificação de permissões
│   ├── planos.py             ✅ Stripe + limites de plano
│   ├── gerenciador_torneio.py ✅ Lógica de torneios
│   └── gerenciador_partidas.py ✅ Lógica de partidas
│
├── templates/
│   ├── login.html            ✅ Tela de login (Google OAuth)
│   ├── dashboard.html        ✅ Painel principal
│   ├── cadastro_jogadores.html ✅ Criação de torneios
│   └── torneio.html          ✅ Visualização de torneio
│
└── static/
    ├── css/                  ✅ Estilos
    └── imagens/              ✅ Assets
```

---

## 🔍 Módulo 4 — Autenticação (Responsável: Eduardo)

### Funcionalidades Implementadas ✅

1. **Google OAuth 2.0** — Único método de login
2. **Decorators de Proteção**
   - `@login_required` — Requer estar logado
   - `@roles_required("admin", "organizador")` — Requer role específica

3. **Sistema de Roles**
   - `admin` — Acesso total
   - `organizador` — Pode criar torneios
   - `arbitro` — Pode registrar resultados
   - `visualizador` — Apenas visualiza (padrão)

4. **Validação de Permissões** — `pode_gerenciar_torneio()` em `app/utils/autorizacao.py`

### Como Testar

```python
# Em uma rota protegida:
@bp.route("/admin")
@roles_required("admin")
def admin_panel():
    return f"Bem-vindo, {g.usuario['nome']}!"
```

---

## 🗂️ Arquivos Removidos e Por Quê

| Arquivo | Razão | Status |
|---------|-------|--------|
| `main.py` | Interface CLI ultrapassada (agora é web) | ✅ Removido |
| `.env` (valores) | Credenciais sensíveis | ✅ No .gitignore |
| `.DS_Store` | Metadados macOS | ✅ No .gitignore |
| `database.db` | Banco muda com uso (teste vs produção) | ✅ No .gitignore |

---

## ✅ Checklist Final

- [ ] Google OAuth configurado no `.env`
- [ ] `python run.py` executa sem erros
- [ ] Consegue fazer login com Google
- [ ] Painel principal carrega
- [ ] Pode criar torneio (role organizador)
- [ ] Sistema de permissões funciona

---

## 🆘 Troubleshooting

### "GOOGLE_CLIENT_ID not configured"
→ Verifique se `.env` existe e tem os valores preenchidos

### "Module not found: authlib"
→ Execute: `pip install -r requirements.txt`

### "Port 5000 already in use"
→ Feche outra instância do Flask ou use: `python run.py --port 5001`

### Banco de dados corrompido
→ Delete `database.db` (será recriado no próximo login)

---

## 📞 Contato

Dúvidas sobre cada módulo:
- **Módulo 1 (BD):** André
- **Módulo 2 (Lógica):** João Pedro
- **Módulo 3 (Interface):** Letícia
- **Módulo 4 (Auth):** Eduardo
