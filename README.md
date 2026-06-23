# Olympus Arena

> Sistema completo para geração e gerenciamento de torneios e campeonatos esportivos e digitais — tudo em um só lugar.

---

## Descrição

O **Olympus Arena** é uma plataforma web para organizar e gerenciar competições de qualquer tipo, sejam esportes presenciais ou jogos digitais. O sistema centraliza cadastro de participantes, geração de chaves, acompanhamento de resultados e ranking em tempo real, eliminando a necessidade de usar Excel, WhatsApp e outras ferramentas dispersas.

---

## Visão Geral do Projeto

Hoje, organizar um torneio exige coordenar diversas ferramentas ao mesmo tempo: planilhas para o chaveamento, grupos de mensagens para comunicar resultados, anotações manuais para atualizar o ranking. Esse processo é trabalhoso, propenso a erros e pouco profissional.

O **Olympus Arena** foi desenvolvido para resolver esse problema. A plataforma reúne todas as etapas da organização de um campeonato em um único sistema: do cadastro dos participantes até a definição do campeão, tudo de forma automatizada, visual e acessível para empresas, clubes e jogadores.

---

## Funcionalidades Principais

- **Criação de torneios** — configure o formato, regras e número de participantes
- **Registro de jogadores e times** — cadastre participantes individualmente ou em equipes
- **Geração automática de partidas** — o sistema forma os confrontos e define as chaves
- **Cálculo automático de pontuação** — resultados registrados atualizam o ranking instantaneamente
- **Ranking em tempo real** — classificação sempre atualizada após cada partida
- **Acompanhamento ao vivo** — visualize o andamento do torneio fase a fase
- **Controle de acesso** — níveis de permissão para organizadores, árbitros e jogadores

---

## Módulos do Sistema

O projeto é dividido em quatro módulos principais:

**Módulo 1 — Banco de Dados e APIs**
Responsável por guardar todas as informações do sistema (torneios, jogadores, resultados, ranking) e criar os canais de comunicação entre o site e onde os dados ficam armazenados.

**Módulo 2 — Lógica do Torneio**
Responsável pelos algoritmos que decidem quem joga contra quem, calculam o ranking e definem quem avança para a próxima fase. É o núcleo de programação do sistema.

**Módulo 3 — Interface do Site**
Responsável pela parte visual com a qual o usuário interage: botões, chave do torneio, ranking, com design bonito e funcional.

**Módulo 4 — Autenticação, Permissões e Segurança**
Responsável pelo cadastro e login de usuários com criptografia de senha, e pelo gerenciamento dos níveis de permissão dentro da plataforma.

---

## Como Rodar o Projeto

### Configuração do login com Google

O projeto usa Google OpenID Connect para autenticar usuários. A aplicação não
armazena senhas.

1. Copie `.env.exemplo` para `.env`.
2. Gere uma chave para `SECRET_KEY`:

   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

3. No Google Cloud Console, crie um cliente OAuth do tipo **Aplicativo da Web**.
4. Cadastre estas URIs de redirecionamento:

   ```text
   https://projetofinalra-1p.onrender.com/auth/google/callback
   http://127.0.0.1:5000/login/google/callback
   ```

5. Preencha `GOOGLE_CLIENT_ID` e `GOOGLE_CLIENT_SECRET` no arquivo `.env`.
   No Render, configure também:

   ```env
   GOOGLE_REDIRECT_URI=https://projetofinalra-1p.onrender.com/auth/google/callback
   PREFERRED_URL_SCHEME=https
   SESSION_COOKIE_SECURE=true
   ```
6. Defina os níveis por e-mail, separando vários e-mails por vírgula:

   ```env
   ADMIN_EMAILS=admin@exemplo.com
   ORGANIZADOR_EMAILS=organizador@exemplo.com
   ARBITRO_EMAILS=arbitro@exemplo.com
   ```

Usuários não listados recebem a role `visualizador`. O cadastro local é criado
automaticamente no primeiro login confirmado pelo Google.

### Pré-requisitos

Antes de tudo, você precisa ter instalado no computador:

- **Python 3.10 ou superior** → baixe em https://www.python.org/downloads/ (durante a instalação, marque a opção **"Add Python to PATH"**)
- **Git** → baixe em https://git-scm.com/downloads (pode deixar todas as opções no padrão)

---

### Primeira vez — baixando o projeto

1. Abra o **VS Code** (ou outra IDE de sua preferência) e use o terminal integrado:
   - No VS Code: vá em **Terminal → New Terminal** na barra de menus (ou use o atalho `` Ctrl + ` ``)

2. Navegue até a pasta onde quer salvar o projeto. Por exemplo, para salvar na Área de Trabalho:
   ```bash
   cd Desktop
   ```

3. Baixe o projeto do GitHub:
   ```bash
   git clone https://github.com/andremv1808-hue/ProjetoFinalRA-1P.git
   ```

4. Entre na pasta do projeto:
   ```bash
   cd ProjetoFinalRA-1P
   ```

5. Instale as dependências (só precisa fazer isso uma vez):
   ```bash
   pip install -r requirements.txt
   ```

6. Inicie o servidor:
   ```bash
   python run.py
   ```

7. Abra o navegador e acesse: **http://127.0.0.1:5000**

---

### Atualizando — baixando as novidades do projeto

Quando alguém do grupo subir uma atualização no GitHub, faça o seguinte para pegar a versão mais recente:

1. Abra o terminal e entre na pasta do projeto:
   ```bash
   cd Desktop/ProjetoFinalRA-1P
   ```
   *(ajuste o caminho se você salvou em outro lugar)*

2. Baixe as atualizações:
   ```bash
   git pull
   ```

3. Rode o projeto normalmente:
   ```bash
   python run.py
   ```

4. Acesse: **http://127.0.0.1:5000**

---

### Problemas comuns

**"python não é reconhecido como comando"**
→ O Python não foi adicionado ao PATH durante a instalação. Reinstale o Python e marque a opção **"Add Python to PATH"**. No Windows, você pode tentar usar `py run.py` no lugar de `python run.py`.

**"pip não é reconhecido como comando"**
→ Mesmo problema acima. Tente `py -m pip install -r requirements.txt`.

**A página não abre no navegador**
→ Verifique se o terminal ainda está com o servidor rodando (não feche o terminal). Tente acessar http://localhost:5000 como alternativa.

---

## Exemplo de Uso

1. O organizador acessa a plataforma e **cria um novo torneio** (ex: Campeonato de Xadrez — 8 jogadores, eliminatória simples)
2. Os jogadores são **cadastrados** com nome e informações de contato
3. O sistema **gera automaticamente as chaves** da primeira rodada (ex: João vs. André, Letícia vs. Eduardo)
4. Após cada partida, o organizador **registra o resultado** na plataforma
5. O **ranking é atualizado em tempo real** e o sistema define automaticamente os confrontos da próxima fase
6. Ao final, o **campeão é declarado** e o histórico completo do torneio fica salvo

---

## Melhorias Futuras (Roadmap)

- [x] Suporte a múltiplos formatos de torneio (mata-mata, pontos corridos, grupos + mata-mata)
- [x] Critérios de desempate (saldo de gols, gols pró) e estatísticas por jogador
- [x] Exportação da classificação em CSV
- [x] Notificações automáticas para participantes via e-mail (inscrição e campeão)
- [ ] Dashboard analítico com estatísticas de desempenho por jogador
- [ ] App mobile para acompanhamento em tempo real
- [ ] Integração com plataformas de jogos digitais (Discord, Steam)

## Formatos de torneio suportados

- **Pontos corridos** — todos contra todos (round-robin), ranking por pontos.
- **Mata-mata** — eliminação direta com fases (Oitavas → Final). Número ímpar de
  participantes recebe *bye* automático.
- **Grupos + mata-mata** — fase de grupos (round-robin) e os melhores de cada grupo
  avançam para uma fase eliminatória com chaveamento cruzado.

## Rodando os testes

A lógica do torneio é coberta por uma suíte de testes automatizados (`pytest`):

```bash
pip install -r requirements.txt
pytest
```

Os testes usam um banco SQLite temporário e isolado, sem tocar no `database.db`.

## Notificações por e-mail (opcional)

Os participantes podem informar um e-mail (opcional) no cadastro. Quando o SMTP
está configurado no `.env` (`SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`),
o sistema envia automaticamente:

- um aviso de **inscrição** ao criar o torneio;
- o **resultado final** com o campeão ao encerrar.

Sem configuração de SMTP, o envio é silenciosamente ignorado (apenas registrado em
log) e o restante do sistema funciona normalmente.

---

## Equipe

Somos quatro estudantes do primeiro semestre de Engenharia de Software da **PUCPR — Pontifícia Universidade Católica do Paraná**, desenvolvendo este projeto para a disciplina de **Raciocínio Algorítmico** com o objetivo de aprimorar nossa habilidade em Python.

| Nome | Módulo | Responsabilidade |
|---|---|---|
| André Marschal | Módulo 1 | Banco de Dados e APIs |
| João Pedro Pires | Módulo 2 | Lógica do Torneio e Algoritmos |
| Letícia Beatriz | Módulo 3 | Interface e Frontend |
| Eduardo Yonegura | Módulo 4 | Autenticação e Segurança |

---

## Licença

Este projeto foi desenvolvido para fins acadêmicos na **PUCPR — Pontifícia Universidade Católica do Paraná**.

---

*Olympus Arena — porque toda competição merece uma arena à altura.*
