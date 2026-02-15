import argparse
import os
from typing import Dict, List, Tuple

import pandas as pd
from openpyxl.styles import Font


COLUNA_NOME_PRODUTO = "Nome do Produto"
COLUNA_PRECO_CUSTO = "Pre\u00e7o de Custo"
COLUNA_FORNECEDOR = "Fornecedor"
COLUNA_PRECO_VENDA = "Pre\u00e7o de Venda"
COLUNA_IMPOSTO = "Imposto"
COLUNA_LUCRO_LIQUIDO = "Lucro L\u00edquido"

COLUNAS_OBRIGATORIAS = {COLUNA_NOME_PRODUTO, COLUNA_PRECO_CUSTO, COLUNA_FORNECEDOR}
ALIASES_COLUNAS = {
    COLUNA_NOME_PRODUTO: [COLUNA_NOME_PRODUTO, "nome do produto"],
    COLUNA_PRECO_CUSTO: [COLUNA_PRECO_CUSTO, "Preco de Custo", "pre\u00e7o de custo", "preco de custo"],
    COLUNA_FORNECEDOR: [COLUNA_FORNECEDOR, "fornecedor"],
}

DE_PARA_PRODUTOS = {
    "ARROZ TIPO 1": "ARROZ",
    "ARROZ T1": "ARROZ",
    "FEIJAO CARIOCA": "FEIJAO",
    "ACUCAR REFINADO 1KG": "ACUCAR 1KG",
}


def listar_arquivos_excel(pasta_origem: str) -> List[str]:
    arquivos_excel: List[str] = []
    for raiz, _, arquivos in os.walk(pasta_origem):
        for arquivo in arquivos:
            if arquivo.lower().endswith(".xlsx") and not arquivo.startswith("~$"):
                arquivos_excel.append(os.path.join(raiz, arquivo))
    return arquivos_excel


def padronizar_nomes_colunas(df: pd.DataFrame) -> pd.DataFrame:
    mapa_rename: Dict[str, str] = {}
    colunas_lower = {coluna.strip().lower(): coluna for coluna in df.columns}

    for coluna_padrao, aliases in ALIASES_COLUNAS.items():
        for alias in aliases:
            coluna_original = colunas_lower.get(alias.lower())
            if coluna_original:
                mapa_rename[coluna_original] = coluna_padrao
                break

    return df.rename(columns=mapa_rename)


def ler_arquivo_excel(caminho_arquivo: str) -> pd.DataFrame:
    try:
        df = pd.read_excel(caminho_arquivo, engine="openpyxl")
    except Exception as exc:
        raise OSError(f"Arquivo corrompido ou invalido: {caminho_arquivo}") from exc

    df = padronizar_nomes_colunas(df)

    colunas_faltantes = COLUNAS_OBRIGATORIAS.difference(df.columns)
    if colunas_faltantes:
        faltantes = ", ".join(sorted(colunas_faltantes))
        raise KeyError(f"Colunas obrigatorias ausentes ({faltantes}) em {caminho_arquivo}")

    return df


def consolidar_planilhas(arquivos_excel: List[str]) -> Tuple[pd.DataFrame, List[Tuple[str, str]]]:
    dataframes: List[pd.DataFrame] = []
    erros: List[Tuple[str, str]] = []

    for caminho_arquivo in arquivos_excel:
        try:
            df = ler_arquivo_excel(caminho_arquivo)
            df["Arquivo de Origem"] = os.path.basename(caminho_arquivo)
            dataframes.append(df)
        except (OSError, KeyError) as exc:
            erros.append((caminho_arquivo, str(exc)))
            print(f"[ERRO] {exc}")

    if not dataframes:
        raise RuntimeError("Nenhum arquivo valido foi processado.")

    return pd.concat(dataframes, ignore_index=True), erros


def limpar_nomes_produto(df: pd.DataFrame, de_para: Dict[str, str]) -> pd.DataFrame:
    df[COLUNA_NOME_PRODUTO] = (
        df[COLUNA_NOME_PRODUTO]
        .fillna("")
        .astype(str)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
        .str.upper()
    )
    df[COLUNA_NOME_PRODUTO] = df[COLUNA_NOME_PRODUTO].replace(de_para)
    return df


def preencher_preco_custo_nulo(df: pd.DataFrame, estrategia: str = "media") -> pd.DataFrame:
    df[COLUNA_PRECO_CUSTO] = pd.to_numeric(df[COLUNA_PRECO_CUSTO], errors="coerce")

    if estrategia not in {"media", "zero"}:
        raise ValueError("A estrategia deve ser 'media' ou 'zero'.")

    if estrategia == "media":
        media_custo = df[COLUNA_PRECO_CUSTO].mean(skipna=True)
        valor_preenchimento = 0.0 if pd.isna(media_custo) else float(media_custo)
    else:
        valor_preenchimento = 0.0

    df[COLUNA_PRECO_CUSTO] = df[COLUNA_PRECO_CUSTO].fillna(valor_preenchimento)
    return df


def calcular_metricas(df: pd.DataFrame, margem_lucro: float = 0.40, aliquota_imposto: float = 0.15) -> pd.DataFrame:
    df[COLUNA_PRECO_VENDA] = df[COLUNA_PRECO_CUSTO] * (1 + margem_lucro)
    df[COLUNA_IMPOSTO] = df[COLUNA_PRECO_VENDA] * aliquota_imposto
    df[COLUNA_LUCRO_LIQUIDO] = df[COLUNA_PRECO_VENDA] - df[COLUNA_PRECO_CUSTO] - df[COLUNA_IMPOSTO]

    for coluna in [COLUNA_PRECO_CUSTO, COLUNA_PRECO_VENDA, COLUNA_IMPOSTO, COLUNA_LUCRO_LIQUIDO]:
        df[coluna] = df[coluna].round(2)

    return df


def gerar_resumo_fornecedor(df: pd.DataFrame) -> pd.DataFrame:
    resumo = (
        df.groupby(COLUNA_FORNECEDOR, dropna=False, as_index=False)[COLUNA_PRECO_CUSTO]
        .sum()
        .rename(columns={COLUNA_PRECO_CUSTO: "Total de Custo"})
    )
    resumo["Total de Custo"] = resumo["Total de Custo"].round(2)
    return resumo.sort_values(by=COLUNA_FORNECEDOR, na_position="last").reset_index(drop=True)


def formatar_planilha(worksheet) -> None:
    fonte_negrito = Font(bold=True)

    for cell in worksheet[1]:
        cell.font = fonte_negrito

    for coluna in worksheet.iter_cols(min_row=1, max_row=worksheet.max_row, min_col=1, max_col=worksheet.max_column):
        tamanho_maximo = 0
        letra_coluna = coluna[0].column_letter

        for cell in coluna:
            tamanho = len(str(cell.value)) if cell.value is not None else 0
            if tamanho > tamanho_maximo:
                tamanho_maximo = tamanho

        worksheet.column_dimensions[letra_coluna].width = min(tamanho_maximo + 2, 60)


def exportar_relatorio(df_consolidado: pd.DataFrame, df_resumo: pd.DataFrame, caminho_saida: str) -> None:
    with pd.ExcelWriter(caminho_saida, engine="openpyxl") as writer:
        df_consolidado.to_excel(writer, sheet_name="Consolidado", index=False)
        df_resumo.to_excel(writer, sheet_name="Resumo_Fornecedor", index=False)

        formatar_planilha(writer.sheets["Consolidado"])
        formatar_planilha(writer.sheets["Resumo_Fornecedor"])


def executar_etl(pasta_origem: str, caminho_saida: str, estrategia_nulos: str = "media") -> None:
    arquivos_excel = listar_arquivos_excel(pasta_origem)
    if not arquivos_excel:
        raise FileNotFoundError(f"Nenhum arquivo .xlsx encontrado em: {pasta_origem}")

    df_consolidado, erros = consolidar_planilhas(arquivos_excel)
    df_consolidado = limpar_nomes_produto(df_consolidado, DE_PARA_PRODUTOS)
    df_consolidado = preencher_preco_custo_nulo(df_consolidado, estrategia=estrategia_nulos)
    df_consolidado = calcular_metricas(df_consolidado, margem_lucro=0.40, aliquota_imposto=0.15)
    df_resumo = gerar_resumo_fornecedor(df_consolidado)
    exportar_relatorio(df_consolidado, df_resumo, caminho_saida)

    print(f"[OK] Relatorio gerado em: {caminho_saida}")
    if erros:
        print(f"[ATENCAO] {len(erros)} arquivo(s) com erro foram ignorados.")


def ler_argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Automacao ETL para planilhas Excel.")
    parser.add_argument(
        "--pasta-origem",
        default=os.path.join(os.getcwd(), "data"),
        help="Pasta com os arquivos .xlsx de entrada (padrao: ./data).",
    )
    parser.add_argument(
        "--saida",
        default=os.path.join(os.getcwd(), "Relatorio_Final_Contador.xlsx"),
        help="Arquivo Excel de saida.",
    )
    parser.add_argument(
        "--estrategia-nulos",
        choices=["media", "zero"],
        default="media",
        help="Estrategia para preencher nulos em 'Preco de Custo'.",
    )
    return parser.parse_args()


def main() -> None:
    args = ler_argumentos()

    try:
        executar_etl(
            pasta_origem=args.pasta_origem,
            caminho_saida=args.saida,
            estrategia_nulos=args.estrategia_nulos,
        )
    except Exception as exc:
        print(f"[FALHA] Erro durante o ETL: {exc}")
        raise


if __name__ == "__main__":
    main()
