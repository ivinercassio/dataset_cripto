import os
import sys
import requests
import pandas as pd
from datetime import datetime, timezone, timedelta

# ==============================================================================
# CONFIGURAÇÕES DO PIPELINE (Altere apenas esta seção no futuro)
# ==============================================================================
SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"]
INTERVALO = "15m"           # Menor intervalo da Binance entre 10m e 20m
DATA_INICIO_UTC = "2026-12-16 15:00:00"  # Formato: AAAA-MM-DD HH:MM:SS (UTC)
DURACAO_DIAS = 7            # 7 dias (1 semana). Use None para rodar sem prazo final
ARQUIVO_SAIDA = "dados/candles_15m_top5.csv"
LIMIT_CANDLES = 5           # Busca os últimos 5 candles para evitar buracos por atraso
# ==============================================================================

URL_KLINES = "https://data-api.binance.vision/api/v3/klines"


def dentro_do_periodo_ativo() -> bool:
    """Verifica se a data atual ainda está dentro da janela configurada."""
    if DURACAO_DIAS is None:
        return True

    inicio = datetime.strptime(DATA_INICIO_UTC, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    fim = inicio + timedelta(days=DURACAO_DIAS)
    agora = datetime.now(timezone.utc)

    if agora > fim:
        print(f"Coleta encerrada. Prazo de {DURACAO_DIAS} dia(s) atingido em {fim.isoformat()}.")
        return False
    return True


def buscar_candles_fechados(symbol: str) -> list[dict]:
    """Consulta a API pública da Binance e retorna apenas candles já encerrados."""
    params = {
        "symbol": symbol,
        "interval": INTERVALO,
        "limit": LIMIT_CANDLES
    }
    resp = requests.get(URL_KLINES, params=params, timeout=15)
    resp.raise_for_status()
    klines = resp.json()

    agora_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    registros = []

    for k in klines:
        open_time_ms = int(k[0])
        close_time_ms = int(k[6])

        # Descarta o candle atual caso ele ainda não tenha fechado
        if close_time_ms >= agora_ms:
            continue

        registros.append({
            "symbol": symbol,
            "interval": INTERVALO,
            "open_time_utc": datetime.fromtimestamp(open_time_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            "close_time_utc": datetime.fromtimestamp(close_time_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            "open": float(k[1]),
            "high": float(k[2]),
            "low": float(k[3]),
            "close": float(k[4]),
            "volume_base": float(k[5]),
            "volume_usdt": float(k[7]),
            "num_trades": int(k[8])
        })

    return registros


def main():
    if not dentro_do_periodo_ativo():
        sys.exit(0)

    todos_registros = []
    for symbol in SYMBOLS:
        try:
            candles = buscar_candles_fechados(symbol)
            todos_registros.extend(candles)
        except Exception as e:
            print(f"Erro ao coletar {symbol}: {e}")

    if not todos_registros:
        print("Nenhum candle novo fechado encontrado nesta execução.")
        return

    df_novo = pd.DataFrame(todos_registros)
    os.makedirs(os.path.dirname(ARQUIVO_SAIDA), exist_ok=True)

    # Concatena com o histórico existente e remove duplicatas
    if os.path.exists(ARQUIVO_SAIDA):
        df_antigo = pd.read_csv(ARQUIVO_SAIDA)
        df_final = pd.concat([df_antigo, df_novo], ignore_index=True)
    else:
        df_final = df_novo

    df_final.drop_duplicates(subset=["symbol", "open_time_utc"], keep="last", inplace=True)
    df_final.sort_values(by=["open_time_utc", "symbol"], inplace=True)
    df_final.to_csv(ARQUIVO_SAIDA, index=False)

    print(f"Base atualizada com sucesso. Total de registros: {len(df_final)}")


if __name__ == "__main__":
    main()