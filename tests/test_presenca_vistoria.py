"""
Testes E2E do check-in / check-out do vistoriador (backend/presenca.py).

Cobre:
  - check-in no prazo e check-out liberam a comissão
  - check-in antes da antecedência permitida é recusado
  - check-in atrasado exige justificativa e liberação do admin antes do check-out
  - atraso recusado: sem check-out e comissão retida
  - sem check-in: comissão retida até o admin abonar
  - vistoria anterior à data de exigência continua pagando sem presença
  - vistoria de entrada: check-in/check-out sempre opcional
  - outro vistoriador não faz check-in na vistoria alheia
  - cancelar a vistoria descarta a presença do horário
"""

import uuid
from datetime import date, datetime, timedelta

import pytest

from backend import models, auth, presenca

AGENDA = "/api/v1/agenda"
ADMIN = "/api/v1/admin-panel"
PRES = "/api/v1/admin-panel/presencas"

DIA = date(2031, 3, 10)        # data distante para não cruzar com outros testes
DESDE = date(2031, 3, 1)       # exigência de presença a partir daqui


def _h(token):
    return {"Authorization": f"Bearer {token}"}


def _token(email):
    return auth.create_access_token(data={"sub": email}, expires_delta=timedelta(hours=1))


def _momento(hora, minuto, dia=DIA):
    return datetime(dia.year, dia.month, dia.day, hora, minuto, tzinfo=presenca.TZ_APP)


@pytest.fixture
def relogio(monkeypatch):
    """Controla o 'agora' das regras de presença."""
    estado = {"agora": _momento(10, 0)}
    monkeypatch.setattr(presenca, "agora", lambda: estado["agora"])

    def ajustar(hora, minuto, dia=DIA):
        estado["agora"] = _momento(hora, minuto, dia)
    return ajustar


@pytest.fixture
def config_presenca(db):
    """Garante a linha de configuração com tolerância de 15 min e restaura no fim."""
    config = db.query(models.Configuracao).first()
    criada = config is None
    if criada:
        config = models.Configuracao(id=1, max_arquivos=10, percentual_comissao_improdutiva=30.0)
        db.add(config)
        db.flush()
    anterior = (config.tolerancia_checkin_minutos, config.presenca_obrigatoria_desde)
    config.tolerancia_checkin_minutos = 15
    config.presenca_obrigatoria_desde = DESDE
    db.commit()
    yield config
    if criada:
        db.delete(config)
    else:
        config.tolerancia_checkin_minutos, config.presenca_obrigatoria_desde = anterior
    db.commit()


@pytest.fixture
def vistor_token(infra):
    return _token(infra["vistoriador"].email)


@pytest.fixture
def nova_vistoria(db, infra, test_imovel, config_presenca):
    criadas = []

    def _criar(dia=DIA, horario="10:00", valor=50, tipo="SAIDA"):
        agenda = models.Agenda(
            vistoriador_id=infra["vistoriador"].id,
            imovel_id=test_imovel.id,
            data=dia,
            horario=horario,
            disponivel=False,
            tipo=tipo,
            valor_final_vistoria=200,
            valor_vistoriador=valor,
        )
        db.add(agenda)
        db.commit()
        db.refresh(agenda)
        criadas.append(agenda.id)
        return agenda

    yield _criar
    for agenda_id in criadas:
        agenda = db.get(models.Agenda, agenda_id)
        if agenda:
            db.delete(agenda)
    db.commit()


def _checkin(client, token, agenda_id, **dados):
    corpo = {"lat": -15.79, "lng": -47.88, "precisao": 12.0}
    corpo.update(dados)
    return client.post(f"{AGENDA}/presenca/{agenda_id}/checkin", json=corpo, headers=_h(token))


def _checkout(client, token, agenda_id):
    return client.post(f"{AGENDA}/presenca/{agenda_id}/checkout",
                       json={"lat": -15.79, "lng": -47.88, "precisao": 10.0}, headers=_h(token))


def _relatorio(client, token, dia=DIA):
    resp = client.get(f"{AGENDA}/meu-relatorio?mes={dia.month}&ano={dia.year}", headers=_h(token))
    assert resp.status_code == 200, resp.text
    return resp.json()


def _item_relatorio(rel, cod):
    for itens in rel["vistorias_por_imobiliaria"].values():
        for item in itens:
            if item["cod_imovel"] == cod:
                return item
    raise AssertionError("vistoria não encontrada no relatório")


def test_checkin_no_prazo_e_checkout_liberam_comissao(api_client, vistor_token, nova_vistoria, relogio, test_imovel):
    agenda = nova_vistoria()

    rel = _relatorio(api_client, vistor_token)
    assert rel["total_comissao_vistorias"] == 0
    assert rel["total_comissao_retida"] == 50

    relogio(10, 14)  # dentro da tolerância de 15 min
    resp = _checkin(api_client, vistor_token, agenda.id)
    assert resp.status_code == 200, resp.text
    info = resp.json()
    assert info["situacao"] == "EM_ANDAMENTO"
    assert info["checkin_atrasado"] is False
    assert info["checkin_lat"] == -15.79

    assert _checkin(api_client, vistor_token, agenda.id).status_code == 409  # não repete

    relogio(11, 5)
    resp = _checkout(api_client, vistor_token, agenda.id)
    assert resp.status_code == 200, resp.text
    assert resp.json()["situacao"] == "CONCLUIDA"
    assert resp.json()["comissao_liberada"] is True

    rel = _relatorio(api_client, vistor_token)
    item = _item_relatorio(rel, test_imovel.cod_imovel)
    assert item["presenca_situacao"] == "CONCLUIDA"
    assert item["comissao_vistoriador"] == 50
    assert rel["total_comissao_vistorias"] == 50
    assert rel["total_comissao_retida"] == 0

    # A agenda do vistoriador traz a situação da presença
    agenda_lista = api_client.get(f"{AGENDA}/?periodo=todos", headers=_h(vistor_token)).json()
    alvo = next(a for a in agenda_lista if a["id"] == str(agenda.id))
    assert alvo["presenca_info"]["situacao"] == "CONCLUIDA"


def test_checkin_cedo_demais_e_checkout_sem_checkin(api_client, vistor_token, nova_vistoria, relogio):
    agenda = nova_vistoria()
    relogio(8, 30)  # mais de 1h antes
    resp = _checkin(api_client, vistor_token, agenda.id)
    assert resp.status_code == 400
    assert "09:00" in resp.json()["detail"]

    assert _checkout(api_client, vistor_token, agenda.id).status_code == 400

    relogio(9, 5)  # dentro da antecedência
    assert _checkin(api_client, vistor_token, agenda.id).status_code == 200


def test_checkin_atrasado_precisa_de_liberacao(api_client, vistor_token, admin_token, nova_vistoria, relogio, test_imovel):
    agenda = nova_vistoria()
    relogio(10, 40)

    resp = _checkin(api_client, vistor_token, agenda.id)
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "justificativa_necessaria"
    assert resp.json()["detail"]["minutos_atraso"] == 40

    resp = _checkin(api_client, vistor_token, agenda.id, justificativa="Trânsito na BR")
    assert resp.status_code == 200, resp.text
    assert resp.json()["situacao"] == "LIBERACAO_PENDENTE"
    assert resp.json()["checkin_minutos_atraso"] == 40

    assert _checkout(api_client, vistor_token, agenda.id).status_code == 403

    pend = api_client.get(f"{PRES}/?situacao=LIBERACAO_PENDENTE", headers=_h(admin_token))
    assert pend.status_code == 200, pend.text
    assert any(i["agenda_id"] == str(agenda.id) for i in pend.json())
    assert api_client.get(f"{PRES}/pendentes/total", headers=_h(admin_token)).json()["total"] >= 1

    resp = api_client.put(f"{PRES}/{agenda.id}/liberacao", json={"aprovar": True}, headers=_h(admin_token))
    assert resp.status_code == 200, resp.text
    assert resp.json()["presenca"]["situacao"] == "EM_ANDAMENTO"
    assert resp.json()["presenca"]["liberacao_status"] == "APROVADA"

    relogio(11, 30)
    resp = _checkout(api_client, vistor_token, agenda.id)
    assert resp.status_code == 200, resp.text
    assert resp.json()["situacao"] == "CONCLUIDA"
    assert _relatorio(api_client, vistor_token)["total_comissao_vistorias"] == 50


def test_atraso_recusado_retem_comissao(api_client, vistor_token, admin_token, nova_vistoria, relogio, test_imovel):
    agenda = nova_vistoria()
    relogio(11, 0)
    assert _checkin(api_client, vistor_token, agenda.id, justificativa="Carro quebrou").status_code == 200

    # Recusa exige motivo
    resp = api_client.put(f"{PRES}/{agenda.id}/liberacao", json={"aprovar": False}, headers=_h(admin_token))
    assert resp.status_code == 400
    resp = api_client.put(f"{PRES}/{agenda.id}/liberacao",
                          json={"aprovar": False, "observacao": "Cliente reclamou da demora"}, headers=_h(admin_token))
    assert resp.status_code == 200, resp.text
    assert resp.json()["presenca"]["situacao"] == "RECUSADA"

    assert _checkout(api_client, vistor_token, agenda.id).status_code == 403
    rel = _relatorio(api_client, vistor_token)
    item = _item_relatorio(rel, test_imovel.cod_imovel)
    assert item["comissao_vistoriador"] == 0
    assert item["comissao_retida"] == 50

    # Relatório do vistoriador visto pela gestão segue a mesma regra
    resp = api_client.get(f"{ADMIN}/vistoriadores/{agenda.vistoriador_id}/relatorio?mes=3&ano=2031", headers=_h(admin_token))
    assert resp.status_code == 200, resp.text
    assert resp.json()["total_comissao_vistorias"] == 0
    assert resp.json()["total_comissao_retida"] == 50


def test_sem_checkin_admin_abona(api_client, vistor_token, admin_token, nova_vistoria, relogio):
    agenda = nova_vistoria()
    relogio(15, 0)

    lista = api_client.get(f"{PRES}/?data_inicio={DIA}", headers=_h(admin_token)).json()
    alvo = next(i for i in lista if i["agenda_id"] == str(agenda.id))
    assert alvo["presenca"]["situacao"] == "SEM_CHECKIN"

    assert api_client.put(f"{PRES}/{agenda.id}/abonar", json={"observacao": ""}, headers=_h(admin_token)).status_code == 422
    resp = api_client.put(f"{PRES}/{agenda.id}/abonar",
                          json={"observacao": "Celular sem bateria, cliente confirmou"}, headers=_h(admin_token))
    assert resp.status_code == 200, resp.text
    assert resp.json()["presenca"]["situacao"] == "ABONADA"
    assert _relatorio(api_client, vistor_token)["total_comissao_vistorias"] == 50

    # Já válida: não abona de novo, e o vistoriador não faz mais check-in
    assert api_client.put(f"{PRES}/{agenda.id}/abonar", json={"observacao": "de novo"}, headers=_h(admin_token)).status_code == 400
    assert _checkin(api_client, vistor_token, agenda.id).status_code == 400


def test_vistoria_anterior_a_exigencia_paga_sem_presenca(api_client, vistor_token, nova_vistoria, relogio, test_imovel):
    dia_antigo = DESDE - timedelta(days=3)
    nova_vistoria(dia=dia_antigo, valor=70)
    relogio(18, 0, dia=dia_antigo)
    rel = _relatorio(api_client, vistor_token, dia=dia_antigo)
    item = _item_relatorio(rel, test_imovel.cod_imovel)
    # No próprio dia o check-in é oferecido (opcional), mas a comissão já está liberada
    assert item["presenca_situacao"] == "AGUARDANDO_CHECKIN"
    assert item["comissao_vistoriador"] == 70
    assert item["comissao_retida"] == 0

    relogio(9, 0, dia=dia_antigo + timedelta(days=1))  # dia seguinte: some do radar
    item = _item_relatorio(_relatorio(api_client, vistor_token, dia=dia_antigo), test_imovel.cod_imovel)
    assert item["presenca_situacao"] == "NAO_EXIGIDA"
    assert item["comissao_vistoriador"] == 70


def test_checkin_opcional_antes_da_exigencia(api_client, vistor_token, admin_token, nova_vistoria, relogio, test_imovel):
    dia = DESDE - timedelta(days=1)
    agenda = nova_vistoria(dia=dia, valor=80)
    relogio(9, 50, dia=dia)

    lista = api_client.get(f"{AGENDA}/?periodo=todos", headers=_h(vistor_token)).json()
    info = next(a for a in lista if a["id"] == str(agenda.id))["presenca_info"]
    assert info["situacao"] == "AGUARDANDO_CHECKIN"
    assert info["exige_presenca"] is False
    assert info["comissao_liberada"] is True
    assert info["obrigatoria_desde"] == str(DESDE)

    resp = _checkin(api_client, vistor_token, agenda.id)
    assert resp.status_code == 200, resp.text
    assert resp.json()["situacao"] == "EM_ANDAMENTO"
    assert resp.json()["comissao_liberada"] is True

    # Sem check-out a comissão continua paga: ainda é opcional
    item = _item_relatorio(_relatorio(api_client, vistor_token, dia=dia), test_imovel.cod_imovel)
    assert item["comissao_vistoriador"] == 80

    relogio(10, 40, dia=dia)
    assert _checkout(api_client, vistor_token, agenda.id).json()["situacao"] == "CONCLUIDA"

    # Gestão vê o registro; não há o que abonar
    lst = api_client.get(f"{PRES}/?data_inicio={dia}", headers=_h(admin_token)).json()
    assert next(i for i in lst if i["agenda_id"] == str(agenda.id))["presenca"]["situacao"] == "CONCLUIDA"
    assert api_client.put(f"{PRES}/{agenda.id}/abonar", json={"observacao": "teste"}, headers=_h(admin_token)).status_code == 400


def test_entrada_paga_sem_checkin(api_client, vistor_token, admin_token, nova_vistoria, relogio, test_imovel):
    agenda = nova_vistoria(tipo="ENTRADA")  # depois da data de exigência
    relogio(9, 50)
    lista = api_client.get(f"{AGENDA}/?periodo=todos", headers=_h(vistor_token)).json()
    info = next(a for a in lista if a["id"] == str(agenda.id))["presenca_info"]
    assert info["situacao"] == "AGUARDANDO_CHECKIN"
    assert info["exige_presenca"] is False
    assert info["obrigatoria_desde"] is None
    assert info["comissao_liberada"] is True

    relogio(9, 0, dia=DIA + timedelta(days=1))  # passou sem check-in
    rel = _relatorio(api_client, vistor_token)
    assert _item_relatorio(rel, test_imovel.cod_imovel)["presenca_situacao"] == "NAO_EXIGIDA"
    assert rel["total_comissao_vistorias"] == 50
    assert rel["total_comissao_retida"] == 0
    assert api_client.put(f"{PRES}/{agenda.id}/abonar", json={"observacao": "teste"}, headers=_h(admin_token)).status_code == 400


def test_entrada_aceita_checkin_e_checkout_opcionais(api_client, vistor_token, nova_vistoria, relogio):
    agenda = nova_vistoria(tipo="ENTRADA")
    relogio(10, 0)
    resp = _checkin(api_client, vistor_token, agenda.id)
    assert resp.status_code == 200, resp.text
    assert resp.json()["situacao"] == "EM_ANDAMENTO"
    assert resp.json()["comissao_liberada"] is True  # sem check-out também paga
    relogio(11, 0)
    assert _checkout(api_client, vistor_token, agenda.id).json()["situacao"] == "CONCLUIDA"


def test_outro_vistoriador_nao_faz_checkin(api_client, db, nova_vistoria, relogio):
    agenda = nova_vistoria()
    outro = models.Usuario(
        nome="Outro Vistoriador",
        email=f"outro_{uuid.uuid4().hex[:8]}@test-engentoria.com",
        tipo="vistoriador",
        senha=auth.get_password_hash("senha123"),
    )
    db.add(outro)
    db.commit()
    try:
        relogio(10, 0)
        assert _checkin(api_client, _token(outro.email), agenda.id).status_code == 404
    finally:
        db.delete(outro)
        db.commit()


def test_cancelar_vistoria_descarta_presenca(api_client, db, vistor_token, admin_token, nova_vistoria, relogio):
    agenda = nova_vistoria()
    relogio(10, 0)
    assert _checkin(api_client, vistor_token, agenda.id).status_code == 200

    resp = api_client.put(f"{ADMIN}/agenda/{agenda.id}/cancelar", headers=_h(admin_token))
    assert resp.status_code == 200, resp.text
    db.expire_all()
    assert db.query(models.PresencaVistoria).filter_by(agenda_id=agenda.id).count() == 0


def test_soma_sql_igual_a_regra_python(db, nova_vistoria, relogio, api_client, vistor_token, admin_token):
    """condicao_comissao_liberada (somas) concorda com situacao() (relatórios)."""
    a1 = nova_vistoria(horario="08:00", valor=10)   # concluída
    a2 = nova_vistoria(horario="09:00", valor=20)   # sem check-in
    a3 = nova_vistoria(horario="10:00", valor=40)   # abonada
    a4 = nova_vistoria(horario="11:00", valor=80, tipo="ENTRADA")  # opcional, sem check-in
    relogio(8, 0)
    _checkin(api_client, vistor_token, a1.id)
    _checkout(api_client, vistor_token, a1.id)
    api_client.put(f"{PRES}/{a3.id}/abonar", json={"observacao": "ok abonado"}, headers=_h(admin_token))

    from sqlalchemy import func
    total = db.query(func.sum(models.Agenda.valor_vistoriador)).filter(
        models.Agenda.id.in_([a1.id, a2.id, a3.id, a4.id]),
        presenca.condicao_comissao_liberada(DESDE),
    ).scalar()
    assert float(total) == 130


def test_somas_da_gestao_continuam_funcionando(api_client, admin_token, infra, config_presenca):
    """Dashboard financeiro e histórico do vistoriador usam a condição SQL sem erro."""
    assert api_client.get(f"{ADMIN}/dashboard/financial-stats", headers=_h(admin_token)).status_code == 200
    resp = api_client.get(f"{ADMIN}/vistoriadores/{infra['vistoriador'].id}/detalhes", headers=_h(admin_token))
    assert resp.status_code == 200, resp.text
    resp = api_client.put(f"{ADMIN}/configuracoes/", json={"tolerancia_checkin_minutos": 20}, headers=_h(admin_token))
    assert resp.status_code == 200, resp.text
    assert resp.json()["tolerancia_checkin_minutos"] == 20
    assert str(resp.json()["presenca_obrigatoria_desde"]) == str(DESDE)


def test_imobiliaria_ve_horarios_e_locais(api_client, vistor_token, admin_token, grupo_token, nova_vistoria, relogio):
    """A imobiliária vê hora e local do check-in/check-out, sem motivo de atraso nem decisão da gestão."""
    agenda = nova_vistoria()
    relogio(10, 30)
    assert _checkin(api_client, vistor_token, agenda.id, justificativa="Trânsito").status_code == 200
    api_client.put(f"{PRES}/{agenda.id}/liberacao", json={"aprovar": True, "observacao": "ok, avisou antes"},
                   headers=_h(admin_token))
    relogio(11, 20)
    assert _checkout(api_client, vistor_token, agenda.id).status_code == 200

    resp = api_client.get(f"/api/v1/imobiliaria/agenda?start_date={DIA}&end_date={DIA}", headers=_h(grupo_token))
    assert resp.status_code == 200, resp.text
    item = next(a for a in resp.json() if a["id"] == str(agenda.id))
    p = item["presenca"]
    assert p["checkin_lat"] == -15.79 and p["checkout_lat"] == -15.79
    assert p["checkin_em"].startswith("2031-03-10T13:30")  # 10:30 em Brasília = 13:30 UTC
    assert p["checkout_em"] is not None
    for interno in ("liberacao_justificativa", "liberacao_obs_adm", "liberacao_status",
                    "checkin_atrasado", "checkin_minutos_atraso", "comissao_liberada"):
        assert interno not in p
    # Nota interna da gestão e quanto o vistoriador recebe também não saem para a imobiliária.
    assert "observacao_privada" not in item and "valor_vistoriador" not in item
    assert "valor_final_vistoria" in item and item["imovel"] is not None
