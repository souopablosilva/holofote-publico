import re
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP


def digitos(s):
    return re.sub(r"\D", "", s or "")


def centavos(valor):
    """Aceita '1.234,56', '-833,95', 12.5 ou inteiro já em centavos não: sempre reais → centavos."""
    if valor is None or valor == "":
        return 0
    if isinstance(valor, int):
        # CSV às vezes manda centavos numa coluna inteira pequena; aqui o contrato é reais.
        return int((Decimal(valor) * 100).to_integral_value(ROUND_HALF_UP))
    if isinstance(valor, float):
        return int((Decimal(str(valor)) * 100).to_integral_value(ROUND_HALF_UP))
    s = str(valor).strip()
    if not s:
        return 0
    neg = s.startswith("-")
    s = s.replace("R$", "").replace(" ", "").replace("-", "")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        c = int((Decimal(s) * 100).to_integral_value(ROUND_HALF_UP))
    except Exception:
        return 0
    return -c if neg else c


def data_int(valor):
    """Devolve YYYYMMDD. Aceita '02/01/2026 00:00', '2026-01-02' ou 20260102."""
    if isinstance(valor, int):
        return valor
    s = str(valor or "").strip()
    if not s:
        return 0
    if re.fullmatch(r"\d{8}", s):
        return int(s)
    s10 = s[:10]
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return int(datetime.strptime(s10, fmt).strftime("%Y%m%d"))
        except ValueError:
            continue
    return 0


def data_obj(n):
    s = str(n)
    return datetime(int(s[:4]), int(s[4:6]), int(s[6:8]))


def formatar_doc(d):
    d = digitos(d)
    if len(d) == 14:
        return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"
    if len(d) == 11:
        return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"
    return d


def limpar(s):
    return re.sub(r"\s+", " ", (s or "").replace("\n", " ")).strip()


def familia_modalidade(texto):
    from pipeline.funcoes import dobrar
    m = dobrar(texto)
    if not m:
        return "nao_informada"
    if "dispens" in m:
        return "dispensa"
    if "inexig" in m:
        return "inexigibilidade"
    if "concorr" in m:
        return "concorrencia"
    if "pregao" in m and "presen" in m:
        return "pregao_presencial"
    if "pregao" in m or "prega" in m:
        return "pregao_eletronico"
    if "nao aplic" in m or "nao se aplica" in m:
        return "nao_se_aplica"
    return "nao_informada"


def eh_orcamentaria(tipo):
    from pipeline.funcoes import dobrar
    t = dobrar(tipo)
    if not t:
        return None
    if t.startswith("extra"):
        return False
    if t.startswith("orcament"):
        return True
    return None
