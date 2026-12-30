"""Textos e listas fixas de Configurações."""

from __future__ import annotations

from workspace_agent.accounts import repos

# A janela de um espaço: Detalhes no lugar de Conta; sem Pastas e sem App (ficam no Início).
SPACE_TABS = (
    "Detalhes",
    "Repositórios",
    "MCP e plugins",
    "Skills",
    "Temas",
    "Área de trabalho",
)
DASHBOARD = "https://cursor.com/dashboard"
THEME_MARK = "#007FD4"
UNREAD = "Não leu o consumo."
EMPTY_SKILLS = "Nenhuma skill na sua pasta."
DESKTOP_COPY = (
    "Verifica e instala o que este computador precisa para abrir o workspace-agent, "
    "e cria o atalho na área de trabalho e no menu de aplicações. Só faz o que falta."
)
INSTALL = "Instalar"
CLOUDFLARED_ASK = "Instalar o cloudflared?"
CLOUDFLARED_COPY = (
    "Baixa o binário oficial do cloudflared para ~/.local/bin. Ele não corre nesta instalação; "
    "só quando ligar o túnel."
)
FILE_ICONS = (
    "None",
    "Minimal (Cursor)",
    "Seti (Cursor)",
    "Material Icon Theme",
    "VSCode Icons",
)
THEMES = (("darkplus", "Dark+"), ("cdark", "Cursor Dark"), ("clight", "Cursor Light"))
_THEME_NAME = {"darkplus": "Dark+", "cdark": "Cursor Dark", "clight": "Cursor Light"}
_ICON_ID = {
    "None": "",
    "Minimal (Cursor)": "vs-minimal",
    "Seti (Cursor)": "vs-seti",
    "Material Icon Theme": "material-icon-theme",
    "VSCode Icons": "vscode-icons",
}
_HOSTS = repos.HOSTS
NO_BROWSER = "Nenhum navegador Chromium foi encontrado para entrar."
LOGIN_FAILED = "O login do servidor não começou."
REPO_LOGIN_FAILED = "O login no GitHub ou GitLab não começou."
NEED_COMMAND = "Informe o comando do servidor."
NEED_URL = "Informe o endereço do servidor."
DUPLICATE = "Já existe um servidor com esse nome nesta conta."
PLUGIN_FAILED = "O plugin não foi instalado."
NO_MANIFEST = "Essa pasta não tem .cursor-plugin/plugin.json."
MARKET_UNREAD = "Não leu o marketplace."
BRING_MISSING = "Não foi possível ler o outro espaço."
SKILL_LIMIT = 60000
# Na janela de um espaço, a conta e os diretórios não mudam: estas ações ficam no Início e no guia.
_SCOPE_ACTIONS = frozenset(
    {
        "activate",
        "selectFolder",
        "removeFolder",
        "pickFolder",
        "addAccount",
        "editAccount",
        "signOut",
        "erase",
        "clearKey",
        "install",
        "replaceSecret",
        "tunnelOn",
        "tunnelOff",
        "tunnelCheck",
        "tunnelInstall",
    }
)
SPACE_DESKTOP_COPY = "Grava de novo o lançador que abre este espaço."
RECREATE = "Recriar atalho deste espaço"
OTHER_ACCOUNT = "Essa chave é de outra conta. Para usar outra conta, crie outro espaço."
ASK_OTHER_NAME = "O nome dessa chave é diferente do da chave gravada. Confirme se é da mesma conta."
ADD_REFUSED = "A conta não aceitou essa chave. Nada foi gravado."
KEY_OFFLINE = "Não foi possível conferir a chave na conta. Nada foi gravado."
KEY_REFUSED = "A conta não aceitou essa chave. A chave anterior continua."
NO_ACCOUNT = "Este espaço está sem conta. Escolha uma no Início."
# A frase de «Account & Usage» (D9): o que o app não tem, a extensão mostra. Detalhes e Contas usam a mesma.
EXTENSION_NOTE = (
    "Gasto, plano, uso da sessão (5 h) e semanal (7 dias) e o e-mail da conta ficam no painel da extensão, "
    "em Account & Usage → View details. O workspace não guarda chave nem credencial desta conta."
)
EXTENSION_OPEN_LABEL = "Abrir o painel do Claude"
# O aviso das abas MCP e plugins e Skills do espaço com extensão: de onde vem a lista.
EXTENSION_TABS_NOTICE = (
    "Aqui aparece o que é da conta do Claude deste espaço e dos diretórios dele. MCP, plugins e skills do "
    "workspace não se aplicam. O que mudar vale a partir da próxima conversa."
)
CLAUDE_BUSY = "Aguarde a ação anterior terminar."
# As ações que gravariam `mcp.json`, `plugins/` ou `skills.json`: o espaço com extensão as recusa.
_EXTENSION_REFUSED = frozenset(
    {
        "addServer",
        "toggleServer",
        "removeServer",
        "enterServer",
        "bring",
        "searchMarket",
        "addPlugin",
        "togglePlugin",
        "removePlugin",
        "toggleSkill",
        "addSkill",
    }
)
