# Fechamento Diario Automatico (MVP Streamlit)

Aplicacao web de pagina unica para fechamento diario com dois uploads:

- `A) Acionamentos`
- `B) Acordos`

Com um clique em `Processar`, a aplicacao:

- Le arquivos CSV/XLSX com deteccao automatica de separador (`;` ou `,`) e encoding (`utf-8-sig` ou `latin1`)
- Padroniza nomes de colunas e normaliza campos-chave
- Valida esquema minimo e mostra erro amigavel quando faltar coluna
- Remove duplicidades com contagem de linhas removidas
- Calcula KPIs de operacao
- Gera agregacoes por dia/canal e ranking de status/erros
- Exporta `Relatorio_Diario.xlsx` em memoria e libera download

## Esquema minimo esperado

### Acionamentos

- `cpf`
- `contrato`
- `data`
- `canal`
- `status_contato`

### Acordos

- `cpf`
- `contrato`
- `data_acordo`
- `valor_acordo`

## Como rodar

1. Crie e ative um ambiente virtual (opcional):

```bash
python -m venv .venv
.venv\Scripts\activate
```

2. Instale dependencias:

```bash
pip install -r requirements.txt
```

3. Execute o app:

```bash
streamlit run app.py
```

4. No navegador, faca upload de `Acionamentos` e `Acordos` e clique em `Processar`.

## Dependencias

- `streamlit`
- `pandas`
- `openpyxl`
- `xlsxwriter`

## Deploy na Nuvem (Streamlit Community Cloud)

Repositorio publicado para deploy:

- `https://github.com/DonMtys/fechamento-diario-automatico-streamlit`

Passos:

1. Acesse `https://share.streamlit.io/`
2. Clique em **Create app**
3. Selecione:
   - Repository: `DonMtys/fechamento-diario-automatico-streamlit`
   - Branch: `main`
   - Main file path: `app.py`
4. Clique em **Deploy**
5. Compartilhe o link final `*.streamlit.app`

Observacao de seguranca:

- O projeto esta configurado para nao versionar arquivos de dados locais (`.csv` e `.xlsx`) no Git.
