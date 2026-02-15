import io
import time
import unicodedata
from typing import Dict, List, Tuple

import pandas as pd
import streamlit as st

REQUIRED_ACIONAMENTOS = ["cpf", "contrato", "data", "canal", "status_contato"]
REQUIRED_ACORDOS = ["cpf", "contrato", "data_acordo", "valor_acordo"]
MAX_EXPORT_ROWS = 50000
STATUS_CONTATOU_EQUIVALENTES = {
    "CONTATOU",
    "SUCESSO",
    "ENTREGUE",
    "ABERTURA",
    "ABRIU",
    "CLICK",
    "CLIQUE",
    "RESPONDEU",
    "ATENDEU",
    "ATENDIDO",
    "LIDO",
}
ALIASES_ACIONAMENTOS = {
    "cpf": ["cpf", "documento", "tx_destinatario", "destinatario", "destinatarios"],
    "contrato": [
        "contrato",
        "id_contrato",
        "tx_url",
        "url",
        "tx_destinatario",
        "destinatarios",
    ],
    "data": [
        "data",
        "data_contato",
        "ts_data_atualizada",
        "timestamp",
        "data_hora",
        "situacao",
        "situação",
    ],
    "canal": ["canal", "canal_acionamento", "tipo_de_interacao", "tipo_interacao", "origem"],
    "status_contato": [
        "status_contato",
        "status",
        "resultado",
        "tipo_de_interacao",
        "tipo_interacao",
        "razao",
        "razao",
        "situacao",
        "situação",
    ],
    "erro": ["erro", "no_erro_amigavel", "mensagem_erro"],
}
ALIASES_ACORDOS = {
    "cpf": ["cpf", "documento", "tx_destinatario", "destinatario"],
    "contrato": ["contrato", "id_contrato", "tx_url", "url", "tx_destinatario"],
    "data_acordo": ["data_acordo", "data", "data_fechamento", "ts_data_atualizada"],
    "valor_acordo": ["valor_acordo", "valor", "valor_total", "valores_distintos_de_tx_destinatario"],
}
ALIASES_EMAIL = [
    "destinatarios",
    "destinatário",
    "destinatario",
    "email",
    "e_mail",
    "tx_destinatario",
    "recipient",
]
ALIASES_STATUS = [
    "situacao",
    "situação",
    "status",
    "status_envio",
    "razao",
    "razao",
    "resultado",
]
KEYWORDS_SUCESSO = [
    "SUCESSO",
    "ENTREGUE",
    "ENVIADO",
    "DELIVERED",
    "SUCCESS",
]
KEYWORDS_FALHA = [
    "FALHA",
    "ERRO",
    "REJEITADO",
    "BLOCKED",
    "BLOQUEADO",
    "NAO ENTREGUE",
    "UNDELIVERED",
]


class SchemaValidationError(Exception):
    def __init__(self, dataset: str, missing: List[str], detected: List[str]) -> None:
        self.dataset = dataset
        self.missing = missing
        self.detected = detected
        message = (
            f"Colunas obrigatorias ausentes no arquivo '{dataset}': {missing}. "
            f"Colunas detectadas: {detected}"
        )
        super().__init__(message)


def normalize_column_name(column_name: str) -> str:
    column = strip_accents(str(column_name)).strip().lower()
    column = column.replace(":", "")
    column = column.replace(" ", "_")
    column = column.replace("-", "_")
    while "__" in column:
        column = column.replace("__", "_")
    return column


def strip_accents(text: str) -> str:
    if text is None:
        return ""
    normalized = unicodedata.normalize("NFKD", str(text))
    return "".join(char for char in normalized if not unicodedata.combining(char))


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    normalized = [normalize_column_name(col) for col in df.columns]
    df = df.copy()
    df.columns = normalized
    return df


def first_existing_column(df: pd.DataFrame, aliases: List[str]) -> str | None:
    for alias in aliases:
        if alias in df.columns:
            return alias
    return None


def harmonize_columns(df: pd.DataFrame, aliases: Dict[str, List[str]]) -> pd.DataFrame:
    renamed = df.copy()
    for target, alias_list in aliases.items():
        if target in renamed.columns:
            continue
        source = first_existing_column(renamed, alias_list)
        if source:
            renamed[target] = renamed[source]
    return renamed


def harmonize_acionamentos(df: pd.DataFrame) -> pd.DataFrame:
    df = harmonize_columns(df, ALIASES_ACIONAMENTOS)

    if "cpf" not in df.columns and "tx_destinatario" in df.columns:
        df["cpf"] = df["tx_destinatario"]
    if "contrato" not in df.columns:
        if "tx_destinatario" in df.columns:
            df["contrato"] = df["tx_destinatario"]
        elif "tx_url" in df.columns:
            df["contrato"] = df["tx_url"]
    if "data" not in df.columns and "ts_data_atualizada" in df.columns:
        df["data"] = df["ts_data_atualizada"]
    if "canal" not in df.columns:
        df["canal"] = "NAO INFORMADO"
    if "status_contato" not in df.columns:
        df["status_contato"] = "NAO INFORMADO"
    return df


def harmonize_acordos(df: pd.DataFrame) -> pd.DataFrame:
    df = harmonize_columns(df, ALIASES_ACORDOS)

    if "cpf" not in df.columns and "tx_destinatario" in df.columns:
        df["cpf"] = df["tx_destinatario"]
    if "contrato" not in df.columns:
        if "tx_destinatario" in df.columns:
            df["contrato"] = df["tx_destinatario"]
        elif "tx_url" in df.columns:
            df["contrato"] = df["tx_url"]
    return df


def normalize_cpf(series: pd.Series) -> pd.Series:
    original = series.astype("string").fillna("").str.strip()
    digits = original.str.replace(r"\D+", "", regex=True)
    email_like = original.str.contains("@", na=False)
    fallback_email = original.str.lower()

    normalized = digits.mask((digits == "") & email_like, fallback_email)
    normalized = normalized.replace("", pd.NA)
    return normalized


def normalize_contract(series: pd.Series) -> pd.Series:
    normalized = series.astype("string").str.strip()
    normalized = normalized.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "<NA>": pd.NA})
    return normalized


def normalize_text(series: pd.Series) -> pd.Series:
    normalized = series.astype("string").str.strip()
    normalized = normalized.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "<NA>": pd.NA})
    return normalized


def normalize_numeric(series: pd.Series) -> pd.Series:
    cleaned = series.astype("string")
    cleaned = cleaned.str.strip()
    cleaned = cleaned.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "<NA>": pd.NA})
    cleaned = cleaned.str.replace(r"[R$\s]", "", regex=True)
    cleaned = cleaned.str.replace(r"[^\d,.\-]", "", regex=True)

    has_comma = cleaned.str.contains(",", na=False)
    cleaned.loc[has_comma] = (
        cleaned.loc[has_comma].str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    )

    thousand_only = (~has_comma) & cleaned.str.fullmatch(r"-?\d{1,3}(?:\.\d{3})+", na=False)
    cleaned.loc[thousand_only] = cleaned.loc[thousand_only].str.replace(".", "", regex=False)
    return pd.to_numeric(cleaned, errors="coerce")


def parse_dayfirst_date(series: pd.Series) -> pd.Series:
    try:
        return pd.to_datetime(series, errors="coerce", dayfirst=True, format="mixed")
    except TypeError:
        return pd.to_datetime(series, errors="coerce", dayfirst=True)


def parse_dayfirst_date_flexible(series: pd.Series) -> pd.Series:
    parsed = parse_dayfirst_date(series)
    needs_fallback = parsed.isna()

    if needs_fallback.any():
        raw = series.astype("string")
        extracted = raw.str.extract(
            r"(\d{1,2}/\d{1,2}/\d{4}(?:,\s*\d{1,2}:\d{2}(?::\d{2})?)?)",
            expand=False,
        )
        fallback = pd.to_datetime(extracted, errors="coerce", dayfirst=True)
        parsed = parsed.fillna(fallback)

    return parsed


def read_csv_auto(file_bytes: bytes) -> Tuple[pd.DataFrame, Dict[str, str]]:
    encodings = ["utf-8-sig", "latin1"]

    for encoding in encodings:
        try:
            header_text = file_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue

        first_line = header_text.splitlines()[0] if header_text.splitlines() else ""
        preferred_sep = ";" if first_line.count(";") >= first_line.count(",") else ","
        separators = [preferred_sep, "," if preferred_sep == ";" else ";"]

        for separator in separators:
            try:
                df = pd.read_csv(io.BytesIO(file_bytes), encoding=encoding, sep=separator)
                if len(df.columns) > 1 or separator == separators[-1]:
                    return df, {"encoding": encoding, "separador": separator}
            except Exception:
                continue

    raise ValueError("Nao foi possivel ler o CSV. Verifique encoding e separador.")


def read_uploaded_table(uploaded_file) -> Tuple[pd.DataFrame, Dict[str, str]]:
    file_name = uploaded_file.name.lower()
    file_bytes = uploaded_file.getvalue()

    if file_name.endswith(".csv"):
        return read_csv_auto(file_bytes)
    if file_name.endswith(".xlsx"):
        df = pd.read_excel(io.BytesIO(file_bytes), engine="openpyxl")
        return df, {"encoding": "n/a", "separador": "n/a"}

    raise ValueError(f"Formato nao suportado: {uploaded_file.name}. Use CSV ou XLSX.")


def classify_delivery_status(text: str) -> str:
    normalized = strip_accents(str(text)).upper()
    for keyword in KEYWORDS_SUCESSO:
        if keyword in normalized:
            return "SUCESSO"
    for keyword in KEYWORDS_FALHA:
        if keyword in normalized:
            return "FALHA"
    return "OUTRO"


def analyze_delivery_file(uploaded_file) -> Dict[str, object]:
    try:
        raw_df, meta = read_uploaded_table(uploaded_file)
        df = normalize_columns(raw_df)
        columns_detected = list(df.columns)

        email_col = first_existing_column(df, ALIASES_EMAIL)
        status_col = first_existing_column(df, ALIASES_STATUS)

        if not email_col:
            return {
                "ok": False,
                "error": (
                    "Nao achei coluna de e-mail/destinatario. "
                    f"Colunas detectadas: {columns_detected}"
                ),
            }
        if not status_col:
            return {
                "ok": False,
                "error": (
                    "Nao achei coluna de status/situacao. "
                    f"Colunas detectadas: {columns_detected}"
                ),
            }

        work = df.copy()
        work["email_normalizado"] = work[email_col].astype("string").str.strip().str.lower()
        work["email_normalizado"] = work["email_normalizado"].replace(
            {"": pd.NA, "nan": pd.NA, "none": pd.NA, "<na>": pd.NA}
        )

        work["status_classificado"] = work[status_col].astype("string").fillna("").apply(
            classify_delivery_status
        )

        total_registros = int(len(work))
        total_sucesso = int((work["status_classificado"] == "SUCESSO").sum())
        total_falha = int((work["status_classificado"] == "FALHA").sum())
        total_outros = int((work["status_classificado"] == "OUTRO").sum())

        valid_email = work.dropna(subset=["email_normalizado"]).copy()
        linhas_duplicadas = int(valid_email["email_normalizado"].duplicated(keep=False).sum())
        emails_unicos_repetidos = int(
            (valid_email["email_normalizado"].value_counts() > 1).sum()
        )

        repeated_emails = (
            valid_email["email_normalizado"]
            .value_counts()
            .rename_axis("email")
            .reset_index(name="quantidade")
        )
        repeated_emails = repeated_emails[repeated_emails["quantidade"] > 1].head(50)

        return {
            "ok": True,
            "meta": meta,
            "email_col": email_col,
            "status_col": status_col,
            "totais": {
                "registros": total_registros,
                "sucesso": total_sucesso,
                "falha": total_falha,
                "outros": total_outros,
                "linhas_duplicadas_email": linhas_duplicadas,
                "emails_unicos_repetidos": emails_unicos_repetidos,
            },
            "repeated_emails": repeated_emails,
        }
    except Exception as error:  # noqa: BLE001
        return {"ok": False, "error": str(error)}


def validate_schema(df: pd.DataFrame, required_columns: List[str], dataset_name: str) -> None:
    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise SchemaValidationError(dataset_name, missing, list(df.columns))


def clean_acionamentos(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["cpf"] = normalize_cpf(df["cpf"])
    df["contrato"] = normalize_contract(df["contrato"])
    df["data"] = parse_dayfirst_date_flexible(df["data"])
    df["canal"] = normalize_text(df["canal"]).fillna("NAO INFORMADO")
    df["status_contato"] = normalize_text(df["status_contato"]).fillna("NAO INFORMADO").str.upper()
    df["status_contato"] = df["status_contato"].apply(
        lambda x: "CONTATOU" if str(x).upper() in STATUS_CONTATOU_EQUIVALENTES else str(x).upper()
    )

    if "erro" in df.columns:
        df["erro"] = normalize_text(df["erro"]).fillna("SEM_ERRO")
    return df


def clean_acordos(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["cpf"] = normalize_cpf(df["cpf"])
    df["contrato"] = normalize_contract(df["contrato"])
    df["data_acordo"] = parse_dayfirst_date_flexible(df["data_acordo"])
    df["valor_acordo"] = normalize_numeric(df["valor_acordo"])
    return df


def deduplicate(df: pd.DataFrame, subset: List[str]) -> Tuple[pd.DataFrame, int]:
    before = len(df)
    deduped = df.drop_duplicates(subset=subset).reset_index(drop=True)
    removed = before - len(deduped)
    return deduped, removed


def calculate_kpis(acionamentos: pd.DataFrame, acordos: pd.DataFrame) -> Dict[str, float]:
    total_tentativas = int(len(acionamentos))
    total_contatos = int((acionamentos["status_contato"] == "CONTATOU").sum())
    total_acordos = int(len(acordos))
    valor_total_bruto = acordos["valor_acordo"].sum(min_count=1)
    valor_total = 0.0 if pd.isna(valor_total_bruto) else float(valor_total_bruto)

    taxa_contato = (total_contatos / total_tentativas) if total_tentativas else 0.0
    conversao_tentativa = (total_acordos / total_tentativas) if total_tentativas else 0.0
    conversao_contato = (total_acordos / total_contatos) if total_contatos else 0.0

    return {
        "total_tentativas": total_tentativas,
        "total_contatos": total_contatos,
        "total_acordos": total_acordos,
        "soma_valor_acordo": valor_total,
        "taxa_contato": taxa_contato,
        "conversao_por_tentativa": conversao_tentativa,
        "conversao_por_contato": conversao_contato,
    }


def build_aggregations(
    acionamentos: pd.DataFrame, acordos: pd.DataFrame
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    acionamentos_day = acionamentos.copy()
    acionamentos_day["dia"] = acionamentos_day["data"].dt.date
    tentativas_por_dia = (
        acionamentos_day.dropna(subset=["dia"])
        .groupby("dia", as_index=False)
        .agg(
            tentativas=("cpf", "size"),
            contatos=("status_contato", lambda x: int((x == "CONTATOU").sum())),
        )
        .sort_values("dia")
        .reset_index(drop=True)
    )

    acordos_day = acordos.copy()
    acordos_day["dia"] = acordos_day["data_acordo"].dt.date
    acordos_por_dia = (
        acordos_day.dropna(subset=["dia"])
        .groupby("dia", as_index=False)
        .agg(acordos=("cpf", "size"), valor_total=("valor_acordo", "sum"))
        .sort_values("dia")
        .reset_index(drop=True)
    )

    por_canal = (
        acionamentos.groupby("canal", dropna=False)
        .size()
        .reset_index(name="tentativas")
        .sort_values("tentativas", ascending=False)
        .reset_index(drop=True)
    )

    if "erro" in acionamentos.columns:
        ranking = (
            acionamentos.groupby(["status_contato", "erro"], dropna=False)
            .size()
            .reset_index(name="quantidade")
            .sort_values("quantidade", ascending=False)
            .reset_index(drop=True)
        )
    else:
        ranking = (
            acionamentos.groupby("status_contato", dropna=False)
            .size()
            .reset_index(name="quantidade")
            .sort_values("quantidade", ascending=False)
            .reset_index(drop=True)
        )

    return tentativas_por_dia, acordos_por_dia, por_canal, ranking


def build_summary_dataframe(kpis: Dict[str, float], dedup_info: Dict[str, int]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"kpi": "Total de tentativas", "valor": kpis["total_tentativas"]},
            {"kpi": "Total de contatos (CONTATOU)", "valor": kpis["total_contatos"]},
            {"kpi": "Total de acordos", "valor": kpis["total_acordos"]},
            {"kpi": "Soma de valor_acordo", "valor": kpis["soma_valor_acordo"]},
            {"kpi": "Taxa de contato", "valor": kpis["taxa_contato"]},
            {"kpi": "Conversao por tentativa", "valor": kpis["conversao_por_tentativa"]},
            {"kpi": "Conversao por contato", "valor": kpis["conversao_por_contato"]},
            {"kpi": "Duplicidades removidas em Acionamentos", "valor": dedup_info["acionamentos"]},
            {"kpi": "Duplicidades removidas em Acordos", "valor": dedup_info["acordos"]},
        ]
    )


def safe_fill_rate(df: pd.DataFrame, column_name: str) -> float:
    if len(df) == 0:
        return 1.0
    if column_name not in df.columns:
        return 0.0
    return 1 - float(df[column_name].isna().mean())


def compute_quality_score(
    acionamentos: pd.DataFrame,
    acordos: pd.DataFrame,
    dedup_info: Dict[str, int],
    total_before_dedup: int,
) -> Tuple[float, str]:
    fill_rates: List[float] = []

    if len(acionamentos) > 0:
        fill_rates.extend(
            [
                safe_fill_rate(acionamentos, "cpf"),
                safe_fill_rate(acionamentos, "contrato"),
                safe_fill_rate(acionamentos, "data"),
                safe_fill_rate(acionamentos, "status_contato"),
            ]
        )

    if len(acordos) > 0:
        fill_rates.extend(
            [
                safe_fill_rate(acordos, "cpf"),
                safe_fill_rate(acordos, "contrato"),
                safe_fill_rate(acordos, "data_acordo"),
                safe_fill_rate(acordos, "valor_acordo"),
            ]
        )

    fill_component = (sum(fill_rates) / len(fill_rates)) * 100 if fill_rates else 0.0
    duplicates_removed = dedup_info["acionamentos"] + dedup_info["acordos"]
    dup_rate = (duplicates_removed / total_before_dedup) if total_before_dedup else 0.0

    score = max(0.0, min(100.0, fill_component - (dup_rate * 35)))
    if score >= 85:
        label = "EXCELENTE"
    elif score >= 70:
        label = "BOM"
    elif score >= 50:
        label = "ATENCAO"
    else:
        label = "CRITICO"

    return score, label


def build_quality_dataframe(
    acionamentos: pd.DataFrame,
    acordos: pd.DataFrame,
    dedup_info: Dict[str, int],
    pre_dedup_counts: Dict[str, int],
    quality_score: float,
    quality_label: str,
) -> pd.DataFrame:
    total_before_dedup = pre_dedup_counts["acionamentos"] + pre_dedup_counts["acordos"]
    total_removed = dedup_info["acionamentos"] + dedup_info["acordos"]
    dup_rate = (total_removed / total_before_dedup) if total_before_dedup else 0.0

    rows = [
        {"indicador": "Score de qualidade", "valor": round(quality_score, 2), "detalhe": quality_label},
        {
            "indicador": "Registros antes da deduplicacao",
            "valor": total_before_dedup,
            "detalhe": "acionamentos + acordos",
        },
        {
            "indicador": "Duplicidades removidas",
            "valor": total_removed,
            "detalhe": f"taxa {pct(dup_rate)}",
        },
        {
            "indicador": "Preenchimento CPF (acionamentos)",
            "valor": round(safe_fill_rate(acionamentos, "cpf") * 100, 2),
            "detalhe": "quanto maior, melhor",
        },
        {
            "indicador": "Preenchimento Data (acionamentos)",
            "valor": round(safe_fill_rate(acionamentos, "data") * 100, 2),
            "detalhe": "quanto maior, melhor",
        },
        {
            "indicador": "Preenchimento Status (acionamentos)",
            "valor": round(safe_fill_rate(acionamentos, "status_contato") * 100, 2),
            "detalhe": "quanto maior, melhor",
        },
        {
            "indicador": "Preenchimento Valor (acordos)",
            "valor": round(safe_fill_rate(acordos, "valor_acordo") * 100, 2),
            "detalhe": "quanto maior, melhor",
        },
    ]
    return pd.DataFrame(rows)


def format_excel_sheet(writer, sheet_name: str, df: pd.DataFrame) -> None:
    worksheet = writer.sheets[sheet_name]
    workbook = writer.book

    header_fmt = workbook.add_format(
        {
            "bold": True,
            "font_color": "#FFFFFF",
            "bg_color": "#12355B",
            "border": 1,
            "align": "left",
            "valign": "vcenter",
        }
    )
    cell_fmt = workbook.add_format({"border": 1, "font_color": "#102030"})

    rows = len(df)
    cols = len(df.columns)
    table_applied = False
    if rows > 0 and cols > 0:
        worksheet.add_table(
            0,
            0,
            rows,
            cols - 1,
            {
                "columns": [{"header": str(col)} for col in df.columns],
                "style": "Table Style Medium 2",
            },
        )
        table_applied = True
    else:
        for idx, column in enumerate(df.columns):
            worksheet.write(0, idx, str(column), header_fmt)

    worksheet.freeze_panes(1, 0)
    if not table_applied and cols > 0:
        worksheet.autofilter(0, 0, max(rows, 1), max(cols - 1, 0))

    for idx, column_name in enumerate(df.columns):
        max_len = max(
            [len(str(column_name))]
            + [len(str(value)) for value in df[column_name].head(2000).fillna("").tolist()]
        )
        worksheet.set_column(idx, idx, min(max_len + 2, 46), cell_fmt)


def build_excel_in_memory(
    kpis_df: pd.DataFrame,
    quality_df: pd.DataFrame,
    por_canal: pd.DataFrame,
    tentativas_por_dia: pd.DataFrame,
    acordos_por_dia: pd.DataFrame,
    acionamentos_limpos: pd.DataFrame,
    acordos_limpos: pd.DataFrame,
) -> bytes:
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="xlsxwriter", datetime_format="dd/mm/yyyy") as writer:
        kpis_df.to_excel(writer, sheet_name="Resumo", index=False)
        quality_df.to_excel(writer, sheet_name="Qualidade_Dados", index=False)
        por_canal.to_excel(writer, sheet_name="Por_Canal", index=False)
        tentativas_por_dia.to_excel(writer, sheet_name="Tentativas_por_Dia", index=False)
        acordos_por_dia.to_excel(writer, sheet_name="Acordos_por_Dia", index=False)
        acionamentos_limpos.head(MAX_EXPORT_ROWS).to_excel(
            writer, sheet_name="Acionamentos_Limpos", index=False
        )
        acordos_limpos.head(MAX_EXPORT_ROWS).to_excel(writer, sheet_name="Acordos_Limpos", index=False)

        format_excel_sheet(writer, "Resumo", kpis_df)
        format_excel_sheet(writer, "Qualidade_Dados", quality_df)
        format_excel_sheet(writer, "Por_Canal", por_canal)
        format_excel_sheet(writer, "Tentativas_por_Dia", tentativas_por_dia)
        format_excel_sheet(writer, "Acordos_por_Dia", acordos_por_dia)
        format_excel_sheet(writer, "Acionamentos_Limpos", acionamentos_limpos.head(MAX_EXPORT_ROWS))
        format_excel_sheet(writer, "Acordos_Limpos", acordos_limpos.head(MAX_EXPORT_ROWS))

    output.seek(0)
    return output.getvalue()


def pct(value: float) -> str:
    return f"{value * 100:.2f}%"


def brl(value: float) -> str:
    formatted = f"{value:,.2f}"
    formatted = formatted.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


def format_int(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def inject_custom_css() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

        :root {
            --bg-page: radial-gradient(circle at 10% 10%, #0f2740 0%, #0a1728 45%, #070f1a 100%);
            --bg-card: linear-gradient(160deg, rgba(14, 30, 51, 0.92), rgba(8, 19, 33, 0.92));
            --text-main: #e6f1ff;
            --text-soft: #9bb3cc;
            --line-soft: rgba(146, 185, 220, 0.22);
            --accent: #21d4a7;
            --accent-2: #ffb347;
            --accent-3: #45b3ff;
            --danger: #ff6b6b;
        }

        .stApp {
            background: var(--bg-page);
            color: var(--text-main);
            font-family: 'Plus Jakarta Sans', sans-serif;
        }

        .block-container {
            max-width: 1180px;
            padding-top: 2rem;
            padding-bottom: 2.5rem;
        }

        h1, h2, h3 {
            font-family: 'Space Grotesk', sans-serif;
            letter-spacing: 0.2px;
            color: #f5fbff !important;
        }

        p, label, .stMarkdown, .stCaption {
            color: var(--text-main);
        }

        .hero-card {
            border: 1px solid var(--line-soft);
            border-radius: 18px;
            padding: 1.2rem 1.3rem;
            margin-bottom: 1.1rem;
            background: linear-gradient(120deg, rgba(18, 42, 69, 0.86), rgba(10, 24, 40, 0.9));
            box-shadow: 0 14px 38px rgba(4, 12, 21, 0.34);
        }

        .hero-kicker {
            color: var(--accent);
            font-size: 0.82rem;
            font-weight: 700;
            letter-spacing: 1px;
            text-transform: uppercase;
            margin: 0 0 0.3rem 0;
        }

        .hero-title {
            margin: 0;
            font-size: clamp(1.3rem, 3vw, 2rem);
            font-family: 'Space Grotesk', sans-serif;
        }

        .hero-subtitle {
            margin: 0.45rem 0 0 0;
            color: var(--text-soft);
            line-height: 1.5;
        }

        .metric-card {
            border: 1px solid var(--line-soft);
            border-radius: 16px;
            padding: 0.9rem 1rem;
            background: var(--bg-card);
            min-height: 116px;
            box-shadow: 0 12px 26px rgba(0, 0, 0, 0.20);
        }

        .metric-label {
            margin: 0;
            color: var(--text-soft);
            font-size: 0.79rem;
            letter-spacing: 0.4px;
            text-transform: uppercase;
            font-weight: 700;
        }

        .metric-value {
            margin: 0.45rem 0 0 0;
            font-size: clamp(1.1rem, 2.8vw, 1.65rem);
            color: #f7fcff;
            font-weight: 700;
            font-family: 'Space Grotesk', sans-serif;
        }

        .metric-accent-1 .metric-value { color: var(--accent); }
        .metric-accent-2 .metric-value { color: var(--accent-2); }
        .metric-accent-3 .metric-value { color: var(--accent-3); }
        .metric-accent-4 .metric-value { color: #ffe082; }

        div[data-testid="stFileUploader"] {
            border-radius: 14px;
            border: 1px dashed rgba(95, 141, 185, 0.55);
            padding: 0.3rem;
            background: rgba(10, 24, 40, 0.45);
        }

        div[data-testid="stFileUploader"] section {
            background: transparent;
        }

        div[data-testid="stFileUploaderDropzone"] {
            background: rgba(8, 20, 34, 0.35);
            border: 0 !important;
        }

        .stButton button, .stDownloadButton button {
            width: 100%;
            border-radius: 12px;
            border: 1px solid rgba(84, 191, 250, 0.45);
            background: linear-gradient(110deg, #1e8fd8, #00a678);
            color: #f6feff;
            font-weight: 700;
            letter-spacing: 0.2px;
            min-height: 2.7rem;
        }

        .stButton button:hover, .stDownloadButton button:hover {
            border-color: rgba(84, 191, 250, 0.65);
            transform: translateY(-1px);
        }

        div[data-testid="stAlert"] {
            border-radius: 12px;
            border: 1px solid rgba(146, 185, 220, 0.28);
        }

        div[data-testid="stDataFrame"] {
            border-radius: 12px;
            overflow: hidden;
            border: 1px solid rgba(146, 185, 220, 0.20);
            background: rgba(10, 24, 40, 0.55);
        }

        div[data-baseweb="tab-list"] {
            gap: 0.5rem;
            border-bottom: 1px solid rgba(146, 185, 220, 0.22);
            margin-bottom: 0.8rem;
        }

        button[data-baseweb="tab"] {
            background: rgba(12, 30, 49, 0.52);
            border: 1px solid rgba(146, 185, 220, 0.16);
            border-radius: 10px 10px 0 0;
            color: var(--text-soft);
            font-weight: 600;
            padding: 0.52rem 0.9rem;
        }

        button[data-baseweb="tab"][aria-selected="true"] {
            color: #f3fbff;
            border-color: rgba(70, 182, 255, 0.58);
            background: linear-gradient(120deg, rgba(23, 61, 92, 0.86), rgba(15, 45, 72, 0.86));
        }

        div[data-testid="stExpander"] {
            border: 1px solid rgba(146, 185, 220, 0.20);
            border-radius: 12px;
            background: rgba(10, 24, 40, 0.45);
        }

        div[data-testid="stProgressBar"] > div > div > div {
            background: linear-gradient(100deg, #21d4a7, #45b3ff);
        }

        @media (max-width: 900px) {
            .block-container {
                padding-top: 1.2rem;
            }
            .hero-card {
                padding: 1rem;
            }
            .metric-card {
                min-height: 104px;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero() -> None:
    st.markdown(
        """
        <div class="hero-card">
            <p class="hero-kicker">MVP OPERACIONAL</p>
            <h1 class="hero-title">Fechamento Diario Automatico</h1>
            <p class="hero-subtitle">
                Faça upload de acionamentos e acordos, processe em segundos e baixe o relatório final
                com KPIs, deduplicação, agregações e trilha de execução.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_card(column, title: str, value: str, accent: str) -> None:
    column.markdown(
        f"""
        <div class="metric-card {accent}">
            <p class="metric-label">{title}</p>
            <p class="metric-value">{value}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_cards(kpis: Dict[str, float]) -> None:
    top = st.columns(4)
    render_metric_card(top[0], "Total de Tentativas", format_int(kpis["total_tentativas"]), "metric-accent-1")
    render_metric_card(top[1], "Total de Contatos", format_int(kpis["total_contatos"]), "metric-accent-2")
    render_metric_card(top[2], "Total de Acordos", format_int(kpis["total_acordos"]), "metric-accent-3")
    render_metric_card(top[3], "Soma Valor Acordo", brl(kpis["soma_valor_acordo"]), "metric-accent-4")

    bottom = st.columns(3)
    render_metric_card(bottom[0], "Taxa de Contato", pct(kpis["taxa_contato"]), "metric-accent-1")
    render_metric_card(
        bottom[1],
        "Conversao por Tentativa",
        pct(kpis["conversao_por_tentativa"]),
        "metric-accent-2",
    )
    render_metric_card(
        bottom[2],
        "Conversao por Contato",
        pct(kpis["conversao_por_contato"]),
        "metric-accent-3",
    )


def render_quality_panel(quality_score: float, quality_label: str, quality_df: pd.DataFrame) -> None:
    score_int = int(round(quality_score))
    if quality_label == "EXCELENTE":
        badge_color = "#21d4a7"
    elif quality_label == "BOM":
        badge_color = "#45b3ff"
    elif quality_label == "ATENCAO":
        badge_color = "#ffb347"
    else:
        badge_color = "#ff6b6b"

    st.markdown("### Governanca de Dados")
    st.markdown(
        (
            "<div class='metric-card' style='margin-bottom:0.8rem;'>"
            "<p class='metric-label'>Score de Qualidade</p>"
            f"<p class='metric-value'>{score_int}/100 "
            f"<span style='font-size:0.95rem;color:{badge_color};font-family:Plus Jakarta Sans;'>"
            f"{quality_label}</span></p>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )
    st.progress(min(max(score_int, 0), 100))
    st.dataframe(quality_df, use_container_width=True, hide_index=True)


def render_delivery_analysis(uploaded_file) -> None:
    st.markdown("### Analise Rapida do Arquivo Gigante")
    with st.spinner("Analisando status e e-mails duplicados..."):
        quick = analyze_delivery_file(uploaded_file)

    if not quick["ok"]:
        st.error(f"Falha na analise rapida: {quick['error']}")
        return

    totals = quick["totais"]
    meta = quick["meta"]

    st.info(
        f"Arquivo lido com separador `{meta['separador']}` e encoding `{meta['encoding']}`. "
        f"Campos usados: email=`{quick['email_col']}`, status=`{quick['status_col']}`."
    )

    top = st.columns(4)
    render_metric_card(top[0], "Registros", format_int(totals["registros"]), "metric-accent-1")
    render_metric_card(top[1], "Sucesso", format_int(totals["sucesso"]), "metric-accent-2")
    render_metric_card(top[2], "Falha", format_int(totals["falha"]), "metric-accent-3")
    render_metric_card(top[3], "Outros", format_int(totals["outros"]), "metric-accent-4")

    dup_cols = st.columns(2)
    dup_cols[0].metric("Linhas com e-mail repetido", format_int(totals["linhas_duplicadas_email"]))
    dup_cols[1].metric("E-mails unicos repetidos", format_int(totals["emails_unicos_repetidos"]))

    if quick["repeated_emails"].empty:
        st.success("Nao encontrei e-mails repetidos nesse arquivo.")
    else:
        st.warning("Top e-mails repetidos (ate 50):")
        st.dataframe(quick["repeated_emails"], use_container_width=True, hide_index=True)


def suggest_fix(error: Exception) -> str:
    if isinstance(error, SchemaValidationError):
        return (
            "Padronize os nomes das colunas e garanta as obrigatorias no upload. "
            "Ex.: cpf, contrato, data, canal, status_contato e data_acordo, valor_acordo."
        )
    return "Revise o formato dos arquivos (CSV/XLSX), datas e valores numericos."


def process_pipeline(acionamentos_file, acordos_file) -> Dict[str, object]:
    logs: List[str] = []
    times: Dict[str, float] = {}

    def start_stage(stage_name: str) -> float:
        logs.append(f"{stage_name} -> iniciado")
        return time.perf_counter()

    def finish_stage(stage_name: str, started_at: float) -> None:
        elapsed = time.perf_counter() - started_at
        times[stage_name] = elapsed
        logs.append(f"{stage_name} -> concluido em {elapsed:.2f}s")

    try:
        has_acionamentos = acionamentos_file is not None
        has_acordos = acordos_file is not None

        if not has_acionamentos and not has_acordos:
            raise ValueError("Envie pelo menos um arquivo para processar.")

        stage = "leitura"
        started = start_stage(stage)
        if has_acionamentos:
            acionamentos_raw, acionamentos_meta = read_uploaded_table(acionamentos_file)
            acionamentos_meta["modo"] = "upload"
        else:
            acionamentos_raw = pd.DataFrame(columns=REQUIRED_ACIONAMENTOS)
            acionamentos_meta = {"encoding": "n/a", "separador": "n/a", "modo": "auto_vazio"}

        if has_acordos:
            acordos_raw, acordos_meta = read_uploaded_table(acordos_file)
            acordos_meta["modo"] = "upload"
        else:
            acordos_raw = pd.DataFrame(columns=REQUIRED_ACORDOS)
            acordos_meta = {"encoding": "n/a", "separador": "n/a", "modo": "auto_vazio"}
        finish_stage(stage, started)

        stage = "limpeza"
        started = start_stage(stage)
        acionamentos = normalize_columns(acionamentos_raw)
        acordos = normalize_columns(acordos_raw)
        acionamentos = harmonize_acionamentos(acionamentos)
        acordos = harmonize_acordos(acordos)
        finish_stage(stage, started)

        stage = "validacao"
        started = start_stage(stage)
        if has_acionamentos:
            validate_schema(acionamentos, REQUIRED_ACIONAMENTOS, "Acionamentos")
        if has_acordos:
            validate_schema(acordos, REQUIRED_ACORDOS, "Acordos")
        finish_stage(stage, started)

        stage = "dedup"
        started = start_stage(stage)
        acionamentos = clean_acionamentos(acionamentos)
        acordos = clean_acordos(acordos)

        pre_dedup_counts = {
            "acionamentos": len(acionamentos),
            "acordos": len(acordos),
        }

        acionamentos, removed_acion = deduplicate(
            acionamentos, ["cpf", "contrato", "data", "canal", "status_contato"]
        )
        acordos, removed_acordos = deduplicate(
            acordos, ["cpf", "contrato", "data_acordo", "valor_acordo"]
        )
        dedup_info = {"acionamentos": removed_acion, "acordos": removed_acordos}
        finish_stage(stage, started)

        stage = "kpis"
        started = start_stage(stage)
        kpis = calculate_kpis(acionamentos, acordos)
        tentativas_por_dia, acordos_por_dia, por_canal, ranking = build_aggregations(
            acionamentos, acordos
        )
        total_before_dedup = pre_dedup_counts["acionamentos"] + pre_dedup_counts["acordos"]
        quality_score, quality_label = compute_quality_score(
            acionamentos=acionamentos,
            acordos=acordos,
            dedup_info=dedup_info,
            total_before_dedup=total_before_dedup,
        )
        quality_df = build_quality_dataframe(
            acionamentos=acionamentos,
            acordos=acordos,
            dedup_info=dedup_info,
            pre_dedup_counts=pre_dedup_counts,
            quality_score=quality_score,
            quality_label=quality_label,
        )
        kpis_df = build_summary_dataframe(kpis, dedup_info)
        finish_stage(stage, started)

        stage = "export"
        started = start_stage(stage)
        excel_bytes = build_excel_in_memory(
            kpis_df=kpis_df,
            quality_df=quality_df,
            por_canal=por_canal,
            tentativas_por_dia=tentativas_por_dia,
            acordos_por_dia=acordos_por_dia,
            acionamentos_limpos=acionamentos,
            acordos_limpos=acordos,
        )
        finish_stage(stage, started)

        return {
            "ok": True,
            "logs": logs,
            "times": times,
            "kpis": kpis,
            "kpis_df": kpis_df,
            "tentativas_por_dia": tentativas_por_dia,
            "acordos_por_dia": acordos_por_dia,
            "por_canal": por_canal,
            "ranking": ranking,
            "dedup_info": dedup_info,
            "quality_df": quality_df,
            "quality_score": quality_score,
            "quality_label": quality_label,
            "excel_bytes": excel_bytes,
            "meta": {
                "acionamentos": acionamentos_meta,
                "acordos": acordos_meta,
            },
        }
    except Exception as error:
        return {
            "ok": False,
            "logs": logs,
            "times": times,
            "error": str(error),
            "suggestion": suggest_fix(error),
        }


def render_logs(logs: List[str], times: Dict[str, float]) -> None:
    with st.expander("Logs e Tempo de Execucao", expanded=False):
        if logs:
            for log in logs:
                st.write(f"- {log}")
        else:
            st.write("- Nenhum log registrado.")

        if times:
            st.dataframe(
                pd.DataFrame(
                    [{"etapa": stage, "tempo_s": round(value, 3)} for stage, value in times.items()]
                ),
                use_container_width=True,
                hide_index=True,
            )


def main() -> None:
    st.set_page_config(page_title="Fechamento Diario Automatico", layout="wide")
    inject_custom_css()
    render_hero()

    quick_file = st.file_uploader(
        "Analise rapida (1 arquivo): sucesso, falhas e e-mails repetidos",
        type=["csv", "xlsx"],
        accept_multiple_files=False,
        key="quick_analysis_file",
    )
    if quick_file:
        render_delivery_analysis(quick_file)

    st.markdown("---")
    st.markdown("### Fechamento Diario (Acionamentos + Acordos)")

    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("### A) Acionamentos")
        acionamentos_file = st.file_uploader(
            "Upload de acionamentos",
            type=["csv", "xlsx"],
            accept_multiple_files=False,
            label_visibility="collapsed",
        )
    with col_b:
        st.markdown("### B) Acordos")
        acordos_file = st.file_uploader(
            "Upload de acordos",
            type=["csv", "xlsx"],
            accept_multiple_files=False,
            label_visibility="collapsed",
        )

    if st.button("Processar", type="primary"):
        if not acionamentos_file and not acordos_file:
            st.error("Envie pelo menos um arquivo antes de processar.")
        else:
            with st.spinner("Processando fechamento diario..."):
                st.session_state["resultado_pipeline"] = process_pipeline(
                    acionamentos_file=acionamentos_file,
                    acordos_file=acordos_file,
                )

    result = st.session_state.get("resultado_pipeline")
    if not result:
        st.info("Envie os arquivos e clique em Processar para visualizar o painel completo.")
        return

    render_logs(result["logs"], result["times"])

    if not result["ok"]:
        st.error(f"Erro no processamento: {result['error']}")
        st.warning(f"Sugestao: {result['suggestion']}")
        return

    kpis = result["kpis"]
    dedup = result["dedup_info"]
    meta = result["meta"]

    st.success("Processamento concluido com sucesso.")
    info_cols = st.columns(2)
    if meta["acionamentos"]["modo"] == "upload":
        info_cols[0].info(
            "Acionamentos: separador "
            f"`{meta['acionamentos']['separador']}` | encoding `{meta['acionamentos']['encoding']}`."
        )
    else:
        info_cols[0].warning("Acionamentos nao enviado. Tentativas ficaram zeradas.")

    if meta["acordos"]["modo"] == "upload":
        info_cols[1].info(
            f"Acordos: separador `{meta['acordos']['separador']}` | encoding `{meta['acordos']['encoding']}`."
        )
    else:
        info_cols[1].warning("Acordos nao enviado. Acordos e valores ficaram zerados.")

    st.markdown("### KPI do Fechamento")
    render_kpi_cards(kpis)

    st.info(
        f"Duplicidades removidas -> Acionamentos: {dedup['acionamentos']} | "
        f"Acordos: {dedup['acordos']}"
    )
    render_quality_panel(
        quality_score=result["quality_score"],
        quality_label=result["quality_label"],
        quality_df=result["quality_df"],
    )

    tab_exec, tab_det = st.tabs(["Painel Executivo", "Detalhamento Tecnico"])

    with tab_exec:
        st.markdown("### Visao Analitica")
        chart_left, chart_right = st.columns(2)

        with chart_left:
            st.caption("Tentativas e contatos por dia")
            if not result["tentativas_por_dia"].empty:
                daily_contacts = result["tentativas_por_dia"].copy()
                daily_contacts["dia"] = pd.to_datetime(daily_contacts["dia"])
                st.line_chart(daily_contacts.set_index("dia")[["tentativas", "contatos"]], height=280)
            else:
                st.info("Sem dados de tentativas por dia.")

        with chart_right:
            st.caption("Acordos e valor total por dia")
            if not result["acordos_por_dia"].empty:
                daily_agreements = result["acordos_por_dia"].copy()
                daily_agreements["dia"] = pd.to_datetime(daily_agreements["dia"])
                st.bar_chart(daily_agreements.set_index("dia")[["acordos", "valor_total"]], height=280)
            else:
                st.info("Sem dados de acordos por dia.")

        second_row_left, second_row_right = st.columns(2)
        with second_row_left:
            st.caption("Tentativas por canal")
            if not result["por_canal"].empty:
                channel_df = result["por_canal"].head(12).set_index("canal")
                st.bar_chart(channel_df["tentativas"], height=260)
            else:
                st.info("Sem dados por canal.")

        with second_row_right:
            st.caption("Ranking de status/erros")
            st.dataframe(result["ranking"], use_container_width=True, hide_index=True, height=260)

    with tab_det:
        st.markdown("### Tabelas Detalhadas")
        st.write("Tentativas e contatos por dia")
        st.dataframe(result["tentativas_por_dia"], use_container_width=True, hide_index=True)
        st.write("Acordos e valor total por dia")
        st.dataframe(result["acordos_por_dia"], use_container_width=True, hide_index=True)
        st.write("Tentativas por canal")
        st.dataframe(result["por_canal"], use_container_width=True, hide_index=True)
        st.write("Resumo de qualidade")
        st.dataframe(result["quality_df"], use_container_width=True, hide_index=True)

    download_col, _ = st.columns([1.2, 1])
    with download_col:
        st.download_button(
            label="Baixar Relatorio_Diario.xlsx",
            data=result["excel_bytes"],
            file_name="Relatorio_Diario.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
        )


if __name__ == "__main__":
    main()
