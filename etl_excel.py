import argparse
import os
import unicodedata
from typing import Dict, List

import pandas as pd
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter


COL_NOME_PRODUTO = "Nome do Produto"
COL_PRECO_CUSTO = "Pre\u00e7o de Custo"
COL_FORNECEDOR = "Fornecedor"
COL_PRECO_VENDA = "Pre\u00e7o de Venda"
COL_LUCRO_LIQUIDO = "Lucro L\u00edquido"
COL_TOTAL_CUSTO = "Total de Custo"
VALOR_FORNECEDOR_PADRAO = "NAO INFORMADO"

COLUNAS_OBRIGATORIAS = {COL_NOME_PRODUTO, COL_PRECO_CUSTO}
MARGEM_LUCRO = 0.40
ALIQUOTA_IMPOSTO = 0.15

# Exemplo de mapeamento De-Para para padronizar nomes.
DE_PARA_PRODUTOS = {
    "ARROZ TIPO 1 KG": "ARROZ 1KG",
    "FEIJAO CARIOCA 1KG": "FEIJAO 1KG",
    "OLEO DE SOJA 900ML": "OLEO SOJA 900ML",
}

ALIASES_COLUNAS = {
    COL_NOME_PRODUTO: [COL_NOME_PRODUTO, "no_erro_amigavel", "produto", "descricao"],
    COL_PRECO_CUSTO: [
        COL_PRECO_CUSTO,
        "valores distintos de tx_destinatario",
        "valor",
        "custo",
    ],
    COL_FORNECEDOR: [COL_FORNECEDOR, "fornecedor", "origem", "provider"],
}


def normalizar_texto(texto: str) -> str:
    """Normaliza para comparacao: remove acentos, compacta espacos e aplica uppercase."""
    texto = "" if texto is None else str(texto)
    texto = " ".join(texto.strip().split())
    texto = "".join(
        caractere
        for caractere in unicodedata.normalize("NFD", texto)
        if unicodedata.category(caractere) != "Mn"
    )
    return texto.upper()


def listar_arquivos_entrada(pasta_entrada: str) -> List[str]:
    """Percorre a pasta e retorna arquivos .xlsx e .csv."""
    arquivos_entrada: List[str] = []

    for raiz, _, arquivos in os.walk(pasta_entrada):
        for arquivo in arquivos:
            nome = arquivo.lower()
            if arquivo.startswith("~$"):
                continue
            if nome.endswith(".xlsx") or nome.endswith(".csv"):
                arquivos_entrada.append(os.path.join(raiz, arquivo))

    return sorted(arquivos_entrada)


def ler_arquivo_tabular(caminho_arquivo: str) -> pd.DataFrame:
    """Le arquivo xlsx/csv com fallback de encoding para CSV."""
    nome = caminho_arquivo.lower()
    if nome.endswith(".xlsx"):
        return pd.read_excel(caminho_arquivo, engine="openpyxl")
    if nome.endswith(".csv"):
        ultimo_erro: Exception | None = None
        for encoding in ("utf-8-sig", "utf-8", "latin1"):
            try:
                return pd.read_csv(caminho_arquivo, encoding=encoding, sep=None, engine="python")
            except Exception as erro:  # noqa: BLE001
                ultimo_erro = erro
        raise ValueError(f"Falha ao ler CSV: {ultimo_erro}")
    raise ValueError(f"Extensao nao suportada: {caminho_arquivo}")


def encontrar_coluna(
    colunas_normalizadas: Dict[str, str], aliases: List[str]
) -> str | None:
    """Retorna a coluna original equivalente ao primeiro alias encontrado."""
    for alias in aliases:
        coluna = colunas_normalizadas.get(normalizar_texto(alias))
        if coluna:
            return coluna
    return None


def padronizar_colunas_essenciais(df: pd.DataFrame) -> pd.DataFrame:
    """Renomeia colunas equivalentes para o padrao exigido pelo ETL."""
    colunas_normalizadas = {normalizar_texto(coluna): coluna for coluna in df.columns}
    mapeamento: Dict[str, str] = {}

    nome_origem = encontrar_coluna(colunas_normalizadas, ALIASES_COLUNAS[COL_NOME_PRODUTO])
    preco_origem = encontrar_coluna(colunas_normalizadas, ALIASES_COLUNAS[COL_PRECO_CUSTO])
    fornecedor_origem = encontrar_coluna(colunas_normalizadas, ALIASES_COLUNAS[COL_FORNECEDOR])

    if not nome_origem:
        raise KeyError(f"Colunas obrigatorias ausentes: ['{COL_NOME_PRODUTO}']")
    if not preco_origem:
        raise KeyError(f"Colunas obrigatorias ausentes: ['{COL_PRECO_CUSTO}']")

    mapeamento[nome_origem] = COL_NOME_PRODUTO
    mapeamento[preco_origem] = COL_PRECO_CUSTO

    if fornecedor_origem:
        mapeamento[fornecedor_origem] = COL_FORNECEDOR

    df = df.rename(columns=mapeamento)

    colunas_faltantes = COLUNAS_OBRIGATORIAS.difference(df.columns)
    if colunas_faltantes:
        raise KeyError(f"Colunas obrigatorias ausentes: {sorted(colunas_faltantes)}")

    if COL_FORNECEDOR not in df.columns:
        df[COL_FORNECEDOR] = VALOR_FORNECEDOR_PADRAO
        print(f"[INFO] Coluna '{COL_FORNECEDOR}' ausente; preenchida com '{VALOR_FORNECEDOR_PADRAO}'.")

    return df


def ler_e_consolidar_arquivos(arquivos_entrada: List[str]) -> pd.DataFrame:
    """Le os arquivos validos e consolida em um unico DataFrame."""
    dataframes: List[pd.DataFrame] = []

    for caminho_arquivo in arquivos_entrada:
        try:
            df = ler_arquivo_tabular(caminho_arquivo)
            df = padronizar_colunas_essenciais(df)
            df["Arquivo Origem"] = os.path.basename(caminho_arquivo)
            dataframes.append(df)
        except (KeyError, OSError, ValueError) as erro:
            print(f"[AVISO] Arquivo ignorado: {caminho_arquivo}. Motivo: {erro}")
        except Exception as erro:  # noqa: BLE001
            print(f"[AVISO] Falha ao processar {caminho_arquivo}. Motivo: {erro}")

    if not dataframes:
        raise ValueError(
            "Nenhum arquivo valido foi consolidado. Verifique os dados e colunas obrigatorias."
        )

    return pd.concat(dataframes, ignore_index=True)


def padronizar_nome_produto(df: pd.DataFrame, de_para: Dict[str, str]) -> pd.DataFrame:
    """Limpa, normaliza e aplica De-Para na coluna Nome do Produto."""
    serie = (
        df[COL_NOME_PRODUTO]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
        .str.upper()
    )

    de_para_normalizado = {
        chave.strip().upper(): valor.strip().upper() for chave, valor in de_para.items()
    }
    df[COL_NOME_PRODUTO] = serie.replace(de_para_normalizado)
    return df


def tratar_preco_custo(df: pd.DataFrame) -> pd.DataFrame:
    """Valida nulos em Preco de Custo e preenche com media ou zero."""
    serie_bruta = (
        df[COL_PRECO_CUSTO]
        .astype(str)
        .str.replace("R$", "", regex=False)
        .str.replace(" ", "", regex=False)
    )
    if serie_bruta.str.contains(",", na=False).any():
        serie_bruta = serie_bruta.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    else:
        formato_milhar = serie_bruta.str.fullmatch(r"\d{1,3}(\.\d{3})+", na=False)
        if not formato_milhar.empty and formato_milhar.mean() > 0.5:
            serie_bruta = serie_bruta.str.replace(".", "", regex=False)

    df[COL_PRECO_CUSTO] = pd.to_numeric(serie_bruta, errors="coerce")
    media_custo = df[COL_PRECO_CUSTO].mean(skipna=True)
    valor_preenchimento = 0.0 if pd.isna(media_custo) else float(media_custo)

    quantidade_nulos = int(df[COL_PRECO_CUSTO].isna().sum())
    if quantidade_nulos > 0:
        print(
            f"[INFO] {quantidade_nulos} valores nulos em '{COL_PRECO_CUSTO}' preenchidos com "
            f"{valor_preenchimento:.2f}."
        )

    df[COL_PRECO_CUSTO] = df[COL_PRECO_CUSTO].fillna(valor_preenchimento)
    return df


def calcular_colunas_financeiras(df: pd.DataFrame) -> pd.DataFrame:
    """Cria colunas de Preco de Venda, Imposto e Lucro Liquido."""
    df[COL_PRECO_VENDA] = df[COL_PRECO_CUSTO] * (1 + MARGEM_LUCRO)
    df["Imposto"] = df[COL_PRECO_VENDA] * ALIQUOTA_IMPOSTO
    df[COL_LUCRO_LIQUIDO] = df[COL_PRECO_VENDA] - df[COL_PRECO_CUSTO] - df["Imposto"]
    return df


def gerar_resumo_fornecedor(df: pd.DataFrame) -> pd.DataFrame:
    """Agrupa por fornecedor e soma total de custos."""
    resumo = (
        df.groupby(COL_FORNECEDOR, dropna=False, as_index=False)[COL_PRECO_CUSTO]
        .sum()
        .rename(columns={COL_PRECO_CUSTO: COL_TOTAL_CUSTO})
    )
    return resumo


def formatar_planilha_excel(worksheet) -> None:
    """Aplica negrito no cabecalho e ajusta largura das colunas."""
    fonte_negrito = Font(bold=True)

    for celula in worksheet[1]:
        celula.font = fonte_negrito

    for coluna in worksheet.columns:
        letra_coluna = get_column_letter(coluna[0].column)
        maior_tamanho = 0

        for celula in coluna:
            valor = "" if celula.value is None else str(celula.value)
            maior_tamanho = max(maior_tamanho, len(valor))

        worksheet.column_dimensions[letra_coluna].width = min(maior_tamanho + 2, 60)


def exportar_relatorio_excel(
    df_consolidado: pd.DataFrame, df_resumo: pd.DataFrame, arquivo_saida: str
) -> None:
    """Exporta DataFrame consolidado e resumo para arquivo Excel formatado."""
    pasta_saida = os.path.dirname(arquivo_saida)
    if pasta_saida:
        os.makedirs(pasta_saida, exist_ok=True)

    with pd.ExcelWriter(arquivo_saida, engine="openpyxl") as writer:
        df_consolidado.to_excel(writer, sheet_name="Consolidado", index=False)
        df_resumo.to_excel(writer, sheet_name="Resumo_Fornecedor", index=False)

        formatar_planilha_excel(writer.book["Consolidado"])
        formatar_planilha_excel(writer.book["Resumo_Fornecedor"])


def executar_etl_excel(pasta_entrada: str, arquivo_saida: str) -> None:
    """Pipeline principal do processo ETL."""
    if not os.path.isdir(pasta_entrada):
        raise FileNotFoundError(f"Pasta de entrada nao encontrada: {pasta_entrada}")

    arquivos_entrada = listar_arquivos_entrada(pasta_entrada)
    if not arquivos_entrada:
        raise FileNotFoundError(
            f"Nenhum arquivo .xlsx/.csv encontrado em: {pasta_entrada}"
        )

    df_consolidado = ler_e_consolidar_arquivos(arquivos_entrada)
    df_consolidado = padronizar_nome_produto(df_consolidado, DE_PARA_PRODUTOS)
    df_consolidado = tratar_preco_custo(df_consolidado)
    df_consolidado = calcular_colunas_financeiras(df_consolidado)
    df_resumo = gerar_resumo_fornecedor(df_consolidado)

    exportar_relatorio_excel(df_consolidado, df_resumo, arquivo_saida)
    print(f"[SUCESSO] Relatorio gerado em: {arquivo_saida}")


if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(description="ETL de planilhas Excel/CSV.")
    parser.add_argument(
        "--entrada",
        default=os.path.join(base_dir, "data"),
        help="Pasta com arquivos .xlsx/.csv.",
    )
    parser.add_argument(
        "--saida",
        default=os.path.join(base_dir, "Relatorio_Final_Contador.xlsx"),
        help="Arquivo Excel de saida.",
    )
    args = parser.parse_args()

    try:
        executar_etl_excel(args.entrada, args.saida)
    except Exception as erro:  # noqa: BLE001
        print(f"[ERRO] Falha na execucao do ETL: {erro}")
