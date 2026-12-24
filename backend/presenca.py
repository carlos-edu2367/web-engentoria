# backend/presenca.py
"""
Check-in / check-out do vistoriador na vistoria.

Regras:
  - O vistoriador faz check-in ao chegar no imóvel, de ANTECEDENCIA_MAXIMA antes do
    horário até horário + tolerância (Configuracao.tolerancia_checkin_minutos, padrão 15).
  - Check-in depois da tolerância fica registrado como atrasado, com justificativa, e
    precisa de liberação do admin (liberacao_status PENDENTE -> APROVADA/RECUSADA).
    Sem liberação aprovada não há check-out.
  - Check-out ao terminar a vistoria.
  - A comissão (Agenda.valor_vistoriador) só é paga com check-out feito sem atraso ou
    com atraso aprovado, ou quando o admin abona a presença (ABONADA).
  - Vistorias com data anterior a Configuracao.presenca_obrigatoria_desde seguem a regra
    antiga (comissão paga sem presença). Sem data configurada, a regra vale para todas.
    Nelas o check-in é opcional: aparece para a vistoria de hoje em diante e, se feito,
    segue o mesmo fluxo (inclusive liberação de atraso), mas não mexe na comissão.
  - Vistoria de ENTRADA nunca exige presença, em qualquer data: check-in e check-out
    são opcionais, como acima, e a comissão é sempre paga.
  - Localização (latitude/longitude/precisão do navegador) é opcional: se o celular não
    informar, o check-in é aceito e o admin vê que veio sem localização.

Data e horário da agenda estão no horário de Brasília (TZ_APP).
"""

import os
from datetime import date, datetime, time, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from sqlalchemy import and_, exists, or_
from sqlalchemy.orm import Session

from . import models

TZ_APP = ZoneInfo(os.getenv("TZ_APP", "America/Sao_Paulo"))

# Tipos de agenda que são vistorias de verdade (pagam comissão e têm check-in/check-out)
TIPOS_VISTORIA = ['ENTRADA', 'SAIDA', 'CONFERENCIA', 'AVERIGUACAO', 'COMPLEMENTO_VISITA']
# Vistorias em que o check-in/check-out é sempre opcional
TIPOS_PRESENCA_OPCIONAL = ['ENTRADA']
TIPOS_PRESENCA_OBRIGATORIA = [t for t in TIPOS_VISTORIA if t not in TIPOS_PRESENCA_OPCIONAL]

TOLERANCIA_PADRAO = 15
ANTECEDENCIA_MAXIMA = timedelta(minutes=60)

# Situações calculadas (não gravadas)
NAO_EXIGIDA = "NAO_EXIGIDA"                # não é vistoria, ou o check-in era opcional e passou sem ser feito
AGUARDANDO_CHECKIN = "AGUARDANDO_CHECKIN"  # ainda dentro do prazo
SEM_CHECKIN = "SEM_CHECKIN"                # prazo do check-in passou e nada foi feito
LIBERACAO_PENDENTE = "LIBERACAO_PENDENTE"  # check-in atrasado aguardando o admin
RECUSADA = "RECUSADA"                      # admin recusou o atraso: sem comissão
EM_ANDAMENTO = "EM_ANDAMENTO"              # check-in válido, falta o check-out
CONCLUIDA = "CONCLUIDA"                    # check-in e check-out válidos
ABONADA = "ABONADA"                        # admin validou a presença manualmente

# Situações que liberam a comissão quando a presença é obrigatória
SITUACOES_COM_COMISSAO = {CONCLUIDA, ABONADA}


def agora() -> datetime:
    return datetime.now(TZ_APP)


def hoje() -> date:
    return agora().date()


def obter_config(db: Session) -> dict:
    config = db.query(models.Configuracao).first()
    tolerancia = TOLERANCIA_PADRAO
    desde = None
    if config:
        if config.tolerancia_checkin_minutos is not None:
            tolerancia = int(config.tolerancia_checkin_minutos)
        desde = config.presenca_obrigatoria_desde
    return {"tolerancia": tolerancia, "desde": desde}


def exige_presenca(agenda: models.Agenda, desde: Optional[date]) -> bool:
    if agenda.tipo not in TIPOS_PRESENCA_OBRIGATORIA:
        return False
    return desde is None or agenda.data >= desde


def horario_agendado(agenda: models.Agenda) -> datetime:
    try:
        h, m = (int(p) for p in str(agenda.horario).strip()[:5].split(":"))
        hora = time(h, m)
    except (ValueError, TypeError):
        hora = time(0, 0)
    return datetime.combine(agenda.data, hora, tzinfo=TZ_APP)


def limite_checkin(agenda: models.Agenda, tolerancia: int) -> datetime:
    return horario_agendado(agenda) + timedelta(minutes=tolerancia)


def situacao(agenda: models.Agenda, cfg: dict, momento: Optional[datetime] = None) -> str:
    """Situação do check-in/check-out. Não diz se a comissão é paga: ver comissao_liberada()."""
    if agenda.tipo not in TIPOS_VISTORIA:
        return NAO_EXIGIDA
    p = agenda.presenca
    if p and p.liberacao_status == "ABONADA":
        return ABONADA
    if not p or not p.checkin_em:
        momento = momento or agora()
        if not exige_presenca(agenda, cfg["desde"]):
            # Opcional: oferece o check-in de hoje em diante; no passado não há o que mostrar
            return AGUARDANDO_CHECKIN if agenda.data >= momento.date() else NAO_EXIGIDA
        return SEM_CHECKIN if momento > limite_checkin(agenda, cfg["tolerancia"]) else AGUARDANDO_CHECKIN
    if p.checkin_atrasado and p.liberacao_status == "PENDENTE":
        return LIBERACAO_PENDENTE
    if p.checkin_atrasado and p.liberacao_status == "RECUSADA":
        return RECUSADA
    if p.checkout_em:
        return CONCLUIDA
    return EM_ANDAMENTO


def comissao_liberada(agenda: models.Agenda, cfg: dict, momento: Optional[datetime] = None) -> bool:
    if not exige_presenca(agenda, cfg["desde"]):
        return True
    return situacao(agenda, cfg, momento) in SITUACOES_COM_COMISSAO


def condicao_comissao_liberada(desde: Optional[date]):
    """Filtro SQL equivalente a comissao_liberada(), para somas de Agenda.valor_vistoriador."""
    P = models.PresencaVistoria
    presenca_valida = exists().where(and_(
        P.agenda_id == models.Agenda.id,
        or_(
            P.liberacao_status == "ABONADA",
            and_(
                P.checkout_em.isnot(None),
                or_(P.checkin_atrasado == False, P.liberacao_status == "APROVADA"),  # noqa: E712
            ),
        ),
    ))
    # ENTRADA (opcional) e tipos que não são vistoria (LIVRE, FECHADO, IMPRODUTIVA...) não são afetados
    nao_exigida = or_(models.Agenda.tipo.is_(None), models.Agenda.tipo.notin_(TIPOS_PRESENCA_OBRIGATORIA))
    if desde is not None:
        nao_exigida = or_(nao_exigida, models.Agenda.data < desde)
    return or_(nao_exigida, presenca_valida)


def _iso(v):
    return v.isoformat() if v else None


def resumo(agenda: models.Agenda, cfg: dict, momento: Optional[datetime] = None) -> dict:
    """Dados da presença para o frontend (vistoriador e gestão)."""
    momento = momento or agora()
    p = agenda.presenca
    sit = situacao(agenda, cfg, momento)
    limite = limite_checkin(agenda, cfg["tolerancia"])
    # Sem data para os tipos em que a presença nunca passa a ser obrigatória
    desde = cfg["desde"] if agenda.tipo in TIPOS_PRESENCA_OBRIGATORIA else None
    return {
        "situacao": sit,
        "exige_presenca": exige_presenca(agenda, cfg["desde"]),
        "obrigatoria_desde": desde.isoformat() if desde else None,
        "comissao_liberada": comissao_liberada(agenda, cfg, momento),
        "tolerancia_minutos": cfg["tolerancia"],
        "checkin_liberado_em": _iso(horario_agendado(agenda) - ANTECEDENCIA_MAXIMA),
        "checkin_limite": _iso(limite),
        "checkin_em": _iso(p.checkin_em) if p else None,
        "checkin_lat": p.checkin_lat if p else None,
        "checkin_lng": p.checkin_lng if p else None,
        "checkin_precisao": p.checkin_precisao if p else None,
        "checkin_atrasado": bool(p.checkin_atrasado) if p else False,
        "checkin_minutos_atraso": (p.checkin_minutos_atraso or 0) if p else 0,
        "checkout_em": _iso(p.checkout_em) if p else None,
        "checkout_lat": p.checkout_lat if p else None,
        "checkout_lng": p.checkout_lng if p else None,
        "checkout_precisao": p.checkout_precisao if p else None,
        "liberacao_status": p.liberacao_status if p else None,
        "liberacao_justificativa": p.liberacao_justificativa if p else None,
        "liberacao_obs_adm": p.liberacao_obs_adm if p else None,
        "liberacao_decidida_em": _iso(p.liberacao_decidida_em) if p else None,
    }


def descartar(db: Session, agenda_id) -> None:
    """Apaga a presença de um horário que voltou a ficar livre (cancelamento,
    reagendamento, improdutiva), para não valer para a próxima vistoria do horário."""
    p = db.query(models.PresencaVistoria).filter(models.PresencaVistoria.agenda_id == agenda_id).first()
    if p:
        db.delete(p)
