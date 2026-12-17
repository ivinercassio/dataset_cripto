import os
import time
import requests
import pandas as pd
from datetime import datetime, timezone, timedelta

# ==============================================================================
# CONFIGURAÇÕES DO COLETOR
# ==============================================================================
SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"]
INTERVALO = os.getenv("INTERVALO", "30m")
ARQUIVO_SAIDA = os.getenv("ARQUIVO_SAIDA", "dados/criptos_ao_vivo_30m_24h.csv")
MAX_TENTATIVAS = 3
URL_KLINES = "https://data-api.binance.vision/api/v3/klines"
FUSO_BRT = timezone(timedelta(hours=-3))
# ==============================================================================


def buscar_dado_ao_vivo(symbol: str, consulta_utc: str, consulta_brt: str) -> dict | None:
    """Consulta exclusivamente o candle atual em andamento (ao vivo) na Binance."""
    params = {
        "symbol": symbol,
        "interval": INTERVALO,
        "limit": 1
    }

    for tentativa in range(1, MAX_TENTATIVAS + 1):
        try:
            resp = requests.get(URL_KLINES, params=params, timeout=15)
            resp.raise_for_status()
            k = resp.json()[0]

            open_time_ms = int(k[0])
            close_time_ms = int(k[6])

            return {
                "consulta_utc": consulta_utc,
                "consulta_brt": consulta_brt,
                "symbol": symbol,
                "interval": INTERVALO,
                "preco_ao_vivo": float(k[4]),
                "open": float(k[1]),
                "high": float(k[2]),
                "low": float(k[3]),
                "volume_base": float(k[5]),
                "volume_usdt": float(k[7]),
                "num_trades": int(k[8]),
                "candle_open_utc": datetime.fromtimestamp(open_time_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                "candle_close_utc": datetime.fromtimestamp(close_time_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            }
        except Exception as e:
            print(f"[{symbol}] Tentativa {tentativa}/{MAX_TENTATIVAS} falhou: {e}")
            if tentativa < MAX_TENTATIVAS:
                time.sleep(5)

    return None


def main():
    agora_utc = datetime.now(timezone.utc)
    consulta_utc = agora_utc.strftime("%Y-%m-%d %H:%M:%S")
    consulta_brt = agora_utc.astimezone(FUSO_BRT).strftime("%Y-%m-%d %H:%M:%S")

    registros = []
    for symbol in SYMBOLS:
        dado = buscar_dado_ao_vivo(symbol, consulta_utc, consulta_brt)
        if dado is not None:
            registros.append(dado)

    if not registros:
        print(f"[{consulta_utc} UTC] Nenhum dado coletado neste ciclo.")
        return

    df_novo = pd.DataFrame(registros)

    pasta = os.path.dirname(ARQUIVO_SAIDA)
    if pasta:
        os.makedirs(pasta, exist_ok=True)

    escrever_cabecalho = not os.path.exists(ARQUIVO_SAIDA)
    df_novo.to_csv(ARQUIVO_SAIDA, mode="a", header=escrever_cabecalho, index=False)

    print(f"[{consulta_utc} UTC | {consulta_brt} BRT] Salvas {len(registros)} criptos em {ARQUIVO_SAIDA}.")


if __name__ == "__main__":
    main()