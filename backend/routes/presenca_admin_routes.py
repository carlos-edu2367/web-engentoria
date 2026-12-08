# backend/routes/presenca_admin_routes.py
"""
Acompanhamento do check-in/check-out dos vistoriadores pelo painel de Gestão:
lista das vistorias com a situação da presença, liberação de check-in atrasado
e abono de presença. Regras em backend/presenca.py.
"""

from datetime import date
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from .. import models, schemas, presenca
from ..auth import get_current_admin_user
from ..config import get_db

router = APIRouter(
    prefix="/admin-panel/presencas",
    tags=["Presença (check-in/check-out)"],
    dependencies=[Depends(get_current_admin_user)],
)


def _item(agenda: models.Agenda, cfg: dict, momento) -> dict:
    imovel = agenda.imovel
    return {
        "agenda_id": agenda.id,
        "data": agenda.data,
        "horario": agenda.horario,
        "tipo": agenda.tipo,
        "vistoriador_id": agenda.vistoriador_id,
        "vistoriador_nome": agenda.vistoriador.nome if agenda.vistoriador else "—",
        "cod_imovel": imovel.cod_imovel if imovel else None,
        "endereco": imovel.endereco if imovel else None,
        "imobiliaria_nome": imovel.imobiliaria.nome if imovel and imovel.imobiliaria else None,
        "valor_vistoriador": float(agenda.valor_vistoriador or 0),
        "presenca": presenca.resumo(agenda, cfg, momento),
    }


@router.get("/", response_model=List[schemas.PresencaAdminItem], summary="Vistorias com a situação do check-in/check-out")
def listar_presencas(
    data_inicio: Optional[date] = Query(None, description="Padrão: hoje"),
    data_fim: Optional[date] = Query(None, description="Padrão: igual à data_inicio"),
    vistoriador_id: Optional[UUID] = None,
    situacao: Optional[str] = Query(None, description="Filtra por situação calculada, ex.: LIBERACAO_PENDENTE"),
    db: Session = Depends(get_db),
):
    query = db.query(models.Agenda).options(
        joinedload(models.Agenda.imovel).joinedload(models.Imovel.imobiliaria),
        joinedload(models.Agenda.vistoriador),
        joinedload(models.Agenda.presenca),
    ).filter(
        models.Agenda.is_deleted == False,  # noqa: E712
        models.Agenda.tipo.in_(presenca.TIPOS_VISTORIA),
        models.Agenda.imovel_id.isnot(None),
    )

    if situacao == presenca.LIBERACAO_PENDENTE and not data_inicio and not data_fim:
        # Liberações pendentes aparecem sempre, de qualquer data
        query = query.join(models.PresencaVistoria).filter(models.PresencaVistoria.liberacao_status == "PENDENTE")
    else:
        inicio = data_inicio or presenca.hoje()
        fim = data_fim or inicio
        if fim < inicio:
            raise HTTPException(status_code=400, detail="A data final é anterior à inicial.")
        if (fim - inicio).days > 92:
            raise HTTPException(status_code=400, detail="Escolha um período de até 3 meses.")
        query = query.filter(models.Agenda.data.between(inicio, fim))

    if vistoriador_id:
        query = query.filter(models.Agenda.vistoriador_id == vistoriador_id)

    cfg = presenca.obter_config(db)
    momento = presenca.agora()
    itens = [_item(a, cfg, momento) for a in query.order_by(models.Agenda.data, models.Agenda.horario).all()]
    if situacao:
        itens = [i for i in itens if i["presenca"]["situacao"] == situacao]
    return itens


@router.get("/pendentes/total", summary="Quantidade de check-ins atrasados aguardando liberação")
def total_pendentes(db: Session = Depends(get_db)):
    total = db.query(models.PresencaVistoria).join(models.Agenda).filter(
        models.PresencaVistoria.liberacao_status == "PENDENTE",
        models.Agenda.is_deleted == False,  # noqa: E712
        models.Agenda.tipo.in_(presenca.TIPOS_VISTORIA),
    ).count()
    return {"total": total}


def _carregar(db: Session, agenda_id: UUID) -> models.Agenda:
    agenda = db.query(models.Agenda).options(
        joinedload(models.Agenda.imovel).joinedload(models.Imovel.imobiliaria),
        joinedload(models.Agenda.vistoriador),
        joinedload(models.Agenda.presenca),
    ).filter(models.Agenda.id == agenda_id, models.Agenda.is_deleted == False).first()  # noqa: E712
    if not agenda or agenda.tipo not in presenca.TIPOS_VISTORIA:
        raise HTTPException(status_code=404, detail="Vistoria não encontrada.")
    return agenda


@router.put("/{agenda_id}/liberacao", response_model=schemas.PresencaAdminItem, summary="Aprovar ou recusar check-in atrasado")
def decidir_liberacao(
    agenda_id: UUID,
    dados: schemas.LiberacaoPresencaDecisao,
    db: Session = Depends(get_db),
    admin: models.Usuario = Depends(get_current_admin_user),
):
    agenda = _carregar(db, agenda_id)
    p = agenda.presenca
    if not p or p.liberacao_status != "PENDENTE":
        raise HTTPException(status_code=400, detail="Esta vistoria não tem check-in aguardando liberação.")
    observacao = (dados.observacao or "").strip()
    if not dados.aprovar and not observacao:
        raise HTTPException(status_code=400, detail="Informe o motivo da recusa.")

    p.liberacao_status = "APROVADA" if dados.aprovar else "RECUSADA"
    p.liberacao_obs_adm = observacao or None
    p.liberacao_decidida_em = presenca.agora()
    p.liberacao_decidida_por = admin.id
    db.commit()
    db.refresh(agenda)
    return _item(agenda, presenca.obter_config(db), presenca.agora())


@router.put("/{agenda_id}/abonar", response_model=schemas.PresencaAdminItem, summary="Validar a presença manualmente (libera a comissão)")
def abonar_presenca(
    agenda_id: UUID,
    dados: schemas.AbonoPresencaRequest,
    db: Session = Depends(get_db),
    admin: models.Usuario = Depends(get_current_admin_user),
):
    agenda = _carregar(db, agenda_id)
    if not agenda.imovel_id:
        raise HTTPException(status_code=400, detail="Este horário não tem vistoria agendada.")
    cfg = presenca.obter_config(db)
    if presenca.comissao_liberada(agenda, cfg):
        raise HTTPException(status_code=400, detail="A presença desta vistoria já está válida.")

    p = agenda.presenca
    if not p:
        p = models.PresencaVistoria(agenda_id=agenda.id, vistoriador_id=agenda.vistoriador_id)
        db.add(p)
        agenda.presenca = p
    p.liberacao_status = "ABONADA"
    p.liberacao_obs_adm = dados.observacao.strip()
    p.liberacao_decidida_em = presenca.agora()
    p.liberacao_decidida_por = admin.id
    db.commit()
    db.refresh(agenda)
    return _item(agenda, cfg, presenca.agora())
