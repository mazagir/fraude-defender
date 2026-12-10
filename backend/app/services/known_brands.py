"""Catálogo de marcas oficiales y dominios legítimos de Latinoamérica.

Se usa para verificar si un dominio analizado coincide con una entidad real
(banco, fintech, operador, comercio, gobierno) o si es una imitación
fraudulenta (typosquatting / dominio suplantado).

Cada entrada contiene:
- name: nombre comercial de la entidad
- country: país principal (ISO 3166-1 alpha-2)
- kind: banco, fintech, telecom, comercio, gobierno
- domains: dominios oficiales legítimos (raíz, sin www/http)
- aliases: tokens de marca sin TLD usados para detectar suplantaciones
"""
from __future__ import annotations

import re
import unicodedata
from typing import Optional

COUNTRY_NAMES = {
    "AR": "Argentina",
    "BO": "Bolivia",
    "BR": "Brasil",
    "CL": "Chile",
    "CO": "Colombia",
    "CR": "Costa Rica",
    "DO": "República Dominicana",
    "EC": "Ecuador",
    "SV": "El Salvador",
    "GT": "Guatemala",
    "HN": "Honduras",
    "MX": "México",
    "NI": "Nicaragua",
    "PA": "Panamá",
    "PY": "Paraguay",
    "PE": "Perú",
    "UY": "Uruguay",
    "VE": "Venezuela",
}

KNOWN_BRANDS = [
    # ── Colombia ──────────────────────────────────────────────────────────
    {"name": "Bancolombia", "country": "CO", "kind": "banco",
     "domains": ["bancolombia.com", "bancolombia.com.co", "grupobancolombia.com"],
     "aliases": ["bancolombia"]},
    {"name": "Nequi", "country": "CO", "kind": "fintech",
     "domains": ["nequi.com.co", "nequi.com"], "aliases": ["nequi"]},
    {"name": "Davivienda", "country": "CO", "kind": "banco",
     "domains": ["davivienda.com"], "aliases": ["davivienda"]},
    {"name": "Daviplata", "country": "CO", "kind": "fintech",
     "domains": ["daviplata.com", "davivienda.com"], "aliases": ["daviplata"]},
    {"name": "BBVA Colombia", "country": "CO", "kind": "banco",
     "domains": ["bbva.com.co", "bbva.co"], "aliases": ["bbvacolombia"]},
    {"name": "Banco de Bogotá", "country": "CO", "kind": "banco",
     "domains": ["bancodebogota.com", "bancobogota.com"],
     "aliases": ["bancodebogota", "bancobogota"]},
    {"name": "Banco Popular Colombia", "country": "CO", "kind": "banco",
     "domains": ["bancopopular.com.co"], "aliases": ["bancopopular"]},
    {"name": "Banco AV Villas", "country": "CO", "kind": "banco",
     "domains": ["bancoavvillas.com.co"], "aliases": ["bancoavvillas", "avvillas"]},
    {"name": "Scotiabank Colpatria", "country": "CO", "kind": "banco",
     "domains": ["scotiabankcolpatria.com", "colpatria.com"],
     "aliases": ["scotiabankcolpatria", "colpatria"]},
    {"name": "Banco Agrario", "country": "CO", "kind": "banco",
     "domains": ["bancoagrario.gov.co"], "aliases": ["bancoagrario"]},
    {"name": "Bancamía", "country": "CO", "kind": "banco",
     "domains": ["bancamia.com.co"], "aliases": ["bancamia"]},
    {"name": "Banco de Occidente", "country": "CO", "kind": "banco",
     "domains": ["bancodeoccidente.com.co"], "aliases": ["bancodeoccidente"]},
    {"name": "Banco Caja Social", "country": "CO", "kind": "banco",
     "domains": ["bancocajasocial.com"], "aliases": ["bancocajasocial", "cajasocial"]},
    {"name": "Banco Falabella Colombia", "country": "CO", "kind": "banco",
     "domains": ["bancofalabella.com.co"], "aliases": ["bancofalabella"]},
    {"name": "Banco Finandina", "country": "CO", "kind": "banco",
     "domains": ["bancofinandina.com"], "aliases": ["bancofinandina", "finandina"]},
    {"name": "Banco W", "country": "CO", "kind": "banco",
     "domains": ["bancow.com.co"], "aliases": ["bancow"]},
    {"name": "Movii", "country": "CO", "kind": "fintech",
     "domains": ["movii.com.co"], "aliases": ["movii"]},
    {"name": "Addi", "country": "CO", "kind": "fintech",
     "domains": ["addi.com"], "aliases": ["addi"]},
    {"name": "Lulo Bank", "country": "CO", "kind": "fintech",
     "domains": ["lulobank.com"], "aliases": ["lulobank", "lulo"]},
    {"name": "Powwi", "country": "CO", "kind": "fintech",
     "domains": ["powwi.co"], "aliases": ["powwi"]},
    {"name": "Ualá Colombia", "country": "CO", "kind": "fintech",
     "domains": ["uala.com.co"], "aliases": ["uala"]},
    {"name": "Tuya", "country": "CO", "kind": "fintech",
     "domains": ["tuya.com.co"], "aliases": ["tuya"]},
    {"name": "Rappi", "country": "CO", "kind": "comercio",
     "domains": ["rappi.com", "rappi.com.co"], "aliases": ["rappi"]},
    {"name": "Claro Colombia", "country": "CO", "kind": "telecom",
     "domains": ["claro.com.co"], "aliases": ["clarocolombia"]},
    {"name": "Movistar Colombia", "country": "CO", "kind": "telecom",
     "domains": ["movistar.co"], "aliases": ["movistarcolombia"]},
    {"name": "Tigo Colombia", "country": "CO", "kind": "telecom",
     "domains": ["tigo.com.co"], "aliases": ["tigocolombia"]},
    {"name": "ETB", "country": "CO", "kind": "telecom",
     "domains": ["etb.com.co"], "aliases": ["etb"]},
    {"name": "Almacenes Éxito", "country": "CO", "kind": "comercio",
     "domains": ["exito.com"], "aliases": ["exito"]},
    {"name": "Falabella Colombia", "country": "CO", "kind": "comercio",
     "domains": ["falabella.com.co"], "aliases": ["falabella"]},
    {"name": "Alkosto", "country": "CO", "kind": "comercio",
     "domains": ["alkosto.com"], "aliases": ["alkosto"]},
    {"name": "Tiendas D1", "country": "CO", "kind": "comercio",
     "domains": ["d1.com.co"], "aliases": ["tiendasd1"]},
    {"name": "Justo", "country": "CO", "kind": "comercio",
     "domains": ["justo.com.co"], "aliases": ["justo"]},
    {"name": "Colsubsidio", "country": "CO", "kind": "comercio",
     "domains": ["colsubsidio.com"], "aliases": ["colsubsidio"]},

    # ── México ────────────────────────────────────────────────────────────
    {"name": "BBVA México", "country": "MX", "kind": "banco",
     "domains": ["bbva.mx"], "aliases": ["bbvamexico"]},
    {"name": "Banorte", "country": "MX", "kind": "banco",
     "domains": ["banorte.com"], "aliases": ["banorte"]},
    {"name": "Santander México", "country": "MX", "kind": "banco",
     "domains": ["santander.com.mx"], "aliases": ["santandermexico"]},
    {"name": "Banamex", "country": "MX", "kind": "banco",
     "domains": ["banamex.com"], "aliases": ["banamex"]},
    {"name": "HSBC México", "country": "MX", "kind": "banco",
     "domains": ["hsbc.com.mx"], "aliases": ["hsbcmexico"]},
    {"name": "Scotiabank México", "country": "MX", "kind": "banco",
     "domains": ["scotiabank.com.mx"], "aliases": ["scotiabankmexico"]},
    {"name": "Banco Inbursa", "country": "MX", "kind": "banco",
     "domains": ["inbursa.com"], "aliases": ["inbursa"]},
    {"name": "BanCoppel", "country": "MX", "kind": "banco",
     "domains": ["bancoppel.com"], "aliases": ["bancoppel"]},
    {"name": "Nu México", "country": "MX", "kind": "fintech",
     "domains": ["nu.com.mx"], "aliases": ["numexico"]},
    {"name": "Klar", "country": "MX", "kind": "fintech",
     "domains": ["klar.mx"], "aliases": ["klar"]},
    {"name": "Clip", "country": "MX", "kind": "fintech",
     "domains": ["clip.mx"], "aliases": ["clip"]},
    {"name": "Mercado Pago México", "country": "MX", "kind": "fintech",
     "domains": ["mercadopago.com.mx", "mercadolibre.com.mx"],
     "aliases": ["mercadopagomexico"]},
    {"name": "Telcel", "country": "MX", "kind": "telecom",
     "domains": ["telcel.com"], "aliases": ["telcel"]},
    {"name": "AT&T México", "country": "MX", "kind": "telecom",
     "domains": ["att.com.mx"], "aliases": ["attmexico"]},
    {"name": "CFE", "country": "MX", "kind": "gobierno",
     "domains": ["cfe.mx"], "aliases": ["cfe"]},
    {"name": "Coppel", "country": "MX", "kind": "comercio",
     "domains": ["coppel.com"], "aliases": ["coppel"]},
    {"name": "Elektra", "country": "MX", "kind": "comercio",
     "domains": ["elektra.com.mx"], "aliases": ["elektra"]},
    {"name": "Liverpool", "country": "MX", "kind": "comercio",
     "domains": ["liverpool.com.mx"], "aliases": ["liverpool"]},
    {"name": "Soriana", "country": "MX", "kind": "comercio",
     "domains": ["soriana.com"], "aliases": ["soriana"]},

    # ── Brasil ────────────────────────────────────────────────────────────
    {"name": "Itaú Brasil", "country": "BR", "kind": "banco",
     "domains": ["itau.com.br", "itau.com"], "aliases": ["itau"]},
    {"name": "Bradesco", "country": "BR", "kind": "banco",
     "domains": ["bradesco.com.br"], "aliases": ["bradesco"]},
    {"name": "Banco do Brasil", "country": "BR", "kind": "banco",
     "domains": ["bb.com.br"], "aliases": ["bancodobrasil"]},
    {"name": "Caixa Econômica Federal", "country": "BR", "kind": "banco",
     "domains": ["caixa.gov.br"], "aliases": ["caixa"]},
    {"name": "Santander Brasil", "country": "BR", "kind": "banco",
     "domains": ["santander.com.br"], "aliases": ["santanderbrasil"]},
    {"name": "Nubank", "country": "BR", "kind": "fintech",
     "domains": ["nubank.com.br"], "aliases": ["nubank"]},
    {"name": "PicPay", "country": "BR", "kind": "fintech",
     "domains": ["picpay.com"], "aliases": ["picpay"]},
    {"name": "Banco Inter", "country": "BR", "kind": "fintech",
     "domains": ["bancointer.com.br"], "aliases": ["bancointer"]},
    {"name": "C6 Bank", "country": "BR", "kind": "fintech",
     "domains": ["c6bank.com.br"], "aliases": ["c6bank"]},
    {"name": "PagBank", "country": "BR", "kind": "fintech",
     "domains": ["pagbank.com.br"], "aliases": ["pagbank"]},
    {"name": "Mercado Pago Brasil", "country": "BR", "kind": "fintech",
     "domains": ["mercadopago.com.br", "mercadolivre.com.br"],
     "aliases": ["mercadopagobrasil"]},
    {"name": "Magazine Luiza", "country": "BR", "kind": "comercio",
     "domains": ["magazineluiza.com.br"], "aliases": ["magazineluiza"]},
    {"name": "Americanas", "country": "BR", "kind": "comercio",
     "domains": ["americanas.com.br"], "aliases": ["americanas"]},
    {"name": "Vivo Brasil", "country": "BR", "kind": "telecom",
     "domains": ["vivo.com.br"], "aliases": ["vivobrasil"]},
    {"name": "Claro Brasil", "country": "BR", "kind": "telecom",
     "domains": ["claro.com.br"], "aliases": ["clarobrasil"]},

    # ── Argentina ─────────────────────────────────────────────────────────
    {"name": "Banco Nación", "country": "AR", "kind": "banco",
     "domains": ["bna.com.ar"], "aliases": ["banconacion", "bna"]},
    {"name": "Banco Provincia", "country": "AR", "kind": "banco",
     "domains": ["bancoprovincia.com.ar", "provincianet.com.ar"],
     "aliases": ["bancoprovincia"]},
    {"name": "Banco Galicia", "country": "AR", "kind": "banco",
     "domains": ["galicia.com.ar", "bancogalicia.com.ar"],
     "aliases": ["galicia", "bancogalicia"]},
    {"name": "Santander Argentina", "country": "AR", "kind": "banco",
     "domains": ["santander.com.ar"], "aliases": ["santanderargentina"]},
    {"name": "BBVA Argentina", "country": "AR", "kind": "banco",
     "domains": ["bbva.com.ar"], "aliases": ["bbvaargentina"]},
    {"name": "Banco Macro", "country": "AR", "kind": "banco",
     "domains": ["macro.com.ar"], "aliases": ["bancomacro"]},
    {"name": "Banco Credicoop", "country": "AR", "kind": "banco",
     "domains": ["bancocredicoop.coop"], "aliases": ["bancocredicoop"]},
    {"name": "Banco Ciudad", "country": "AR", "kind": "banco",
     "domains": ["bancociudad.com.ar"], "aliases": ["bancociudad"]},
    {"name": "HSBC Argentina", "country": "AR", "kind": "banco",
     "domains": ["hsbc.com.ar"], "aliases": ["hsbcargentina"]},
    {"name": "Mercado Pago Argentina", "country": "AR", "kind": "fintech",
     "domains": ["mercadopago.com.ar", "mercadolibre.com.ar"],
     "aliases": ["mercadopagoargentina"]},
    {"name": "Ualá", "country": "AR", "kind": "fintech",
     "domains": ["uala.com.ar"], "aliases": ["uala"]},
    {"name": "Naranja X", "country": "AR", "kind": "fintech",
     "domains": ["naranjax.com"], "aliases": ["naranjax"]},
    {"name": "Personal Pay", "country": "AR", "kind": "fintech",
     "domains": ["personalpay.com.ar"], "aliases": ["personalpay"]},
    {"name": "Brubank", "country": "AR", "kind": "fintech",
     "domains": ["brubank.com"], "aliases": ["brubank"]},
    {"name": "Lemon", "country": "AR", "kind": "fintech",
     "domains": ["lemon.me"], "aliases": ["lemoncash"]},
    {"name": "Belo", "country": "AR", "kind": "fintech",
     "domains": ["belo.app"], "aliases": ["belo"]},
    {"name": "YPF", "country": "AR", "kind": "comercio",
     "domains": ["ypf.com"], "aliases": ["ypf"]},
    {"name": "Coto", "country": "AR", "kind": "comercio",
     "domains": ["coto.com.ar"], "aliases": ["coto"]},
    {"name": "Carrefour Argentina", "country": "AR", "kind": "comercio",
     "domains": ["carrefour.com.ar"], "aliases": ["carrefourargentina"]},
    {"name": "Claro Argentina", "country": "AR", "kind": "telecom",
     "domains": ["claro.com.ar"], "aliases": ["claroargentina"]},
    {"name": "Movistar Argentina", "country": "AR", "kind": "telecom",
     "domains": ["movistar.com.ar"], "aliases": ["movistarargentina"]},
    {"name": "Personal", "country": "AR", "kind": "telecom",
     "domains": ["personal.com.ar"], "aliases": ["personalargentina"]},

    # ── Chile ─────────────────────────────────────────────────────────────
    {"name": "Banco de Chile", "country": "CL", "kind": "banco",
     "domains": ["bancochile.cl"], "aliases": ["bancochile"]},
    {"name": "BancoEstado", "country": "CL", "kind": "banco",
     "domains": ["bancoestado.cl"], "aliases": ["bancoestado"]},
    {"name": "Santander Chile", "country": "CL", "kind": "banco",
     "domains": ["santander.cl"], "aliases": ["santanderchile"]},
    {"name": "BBVA Chile", "country": "CL", "kind": "banco",
     "domains": ["bbva.cl"], "aliases": ["bbvachile"]},
    {"name": "Banco BCI", "country": "CL", "kind": "banco",
     "domains": ["bci.cl"], "aliases": ["bci"]},
    {"name": "Banco Itaú Chile", "country": "CL", "kind": "banco",
     "domains": ["itau.cl"], "aliases": ["itauchile"]},
    {"name": "Scotiabank Chile", "country": "CL", "kind": "banco",
     "domains": ["scotiabank.cl"], "aliases": ["scotiabankchile"]},
    {"name": "Banco Falabella Chile", "country": "CL", "kind": "banco",
     "domains": ["bancofalabella.cl"], "aliases": ["bancofalabellachile"]},
    {"name": "Banco Security", "country": "CL", "kind": "banco",
     "domains": ["bancosecurity.cl"], "aliases": ["bancosecurity"]},
    {"name": "Ripley", "country": "CL", "kind": "comercio",
     "domains": ["ripley.cl"], "aliases": ["ripley"]},
    {"name": "París", "country": "CL", "kind": "comercio",
     "domains": ["paris.cl"], "aliases": ["pariscl"]},
    {"name": "Cencosud", "country": "CL", "kind": "comercio",
     "domains": ["cencosud.cl"], "aliases": ["cencosud"]},
    {"name": "Mercado Pago Chile", "country": "CL", "kind": "fintech",
     "domains": ["mercadopago.cl"], "aliases": ["mercadopagochile"]},
    {"name": "Mach", "country": "CL", "kind": "fintech",
     "domains": ["mach.cl"], "aliases": ["mach"]},
    {"name": "Tenpo", "country": "CL", "kind": "fintech",
     "domains": ["tenpo.cl"], "aliases": ["tenpo"]},
    {"name": "Claro Chile", "country": "CL", "kind": "telecom",
     "domains": ["claro.cl"], "aliases": ["clarochile"]},
    {"name": "Entel", "country": "CL", "kind": "telecom",
     "domains": ["entel.cl"], "aliases": ["entel"]},
    {"name": "Movistar Chile", "country": "CL", "kind": "telecom",
     "domains": ["movistar.cl"], "aliases": ["movistarchile"]},
    {"name": "WOM", "country": "CL", "kind": "telecom",
     "domains": ["wom.cl"], "aliases": ["wom"]},

    # ── Perú ──────────────────────────────────────────────────────────────
    {"name": "Banco de Crédito del Perú", "country": "PE", "kind": "banco",
     "domains": ["viabcp.com", "bcp.com.pe"], "aliases": ["bcp", "viabcp"]},
    {"name": "Interbank", "country": "PE", "kind": "banco",
     "domains": ["interbank.pe"], "aliases": ["interbank"]},
    {"name": "BBVA Perú", "country": "PE", "kind": "banco",
     "domains": ["bbva.pe", "bbvacontinental.pe"], "aliases": ["bbvaperu"]},
    {"name": "Banco de la Nación Perú", "country": "PE", "kind": "banco",
     "domains": ["bn.com.pe"], "aliases": ["banconacionperu"]},
    {"name": "Scotiabank Perú", "country": "PE", "kind": "banco",
     "domains": ["scotiabank.com.pe"], "aliases": ["scotiabankperu"]},
    {"name": "Yape", "country": "PE", "kind": "fintech",
     "domains": ["yape.com.pe", "yape.pe"], "aliases": ["yape"]},
    {"name": "Plin", "country": "PE", "kind": "fintech",
     "domains": ["plin.pe"], "aliases": ["plin"]},
    {"name": "Bitel", "country": "PE", "kind": "telecom",
     "domains": ["bitel.com.pe"], "aliases": ["bitel"]},
    {"name": "Claro Perú", "country": "PE", "kind": "telecom",
     "domains": ["claro.com.pe"], "aliases": ["claroperu"]},
    {"name": "Movistar Perú", "country": "PE", "kind": "telecom",
     "domains": ["movistar.com.pe"], "aliases": ["movistarperu"]},
    {"name": "Entel Perú", "country": "PE", "kind": "telecom",
     "domains": ["entel.pe"], "aliases": ["entelperu"]},
    {"name": "Plaza Vea", "country": "PE", "kind": "comercio",
     "domains": ["plazavea.com.pe"], "aliases": ["plazavea"]},
    {"name": "Saga Falabella Perú", "country": "PE", "kind": "comercio",
     "domains": ["sagafalabella.com.pe"], "aliases": ["sagafalabella"]},
    {"name": "Tottus", "country": "PE", "kind": "comercio",
     "domains": ["tottus.com.pe"], "aliases": ["tottus"]},
    {"name": "Metro", "country": "PE", "kind": "comercio",
     "domains": ["metro.com.pe"], "aliases": ["metroperu"]},

    # ── Ecuador ───────────────────────────────────────────────────────────
    {"name": "Banco Pichincha", "country": "EC", "kind": "banco",
     "domains": ["pichincha.com", "bancopichincha.com"], "aliases": ["pichincha"]},
    {"name": "Banco Guayaquil", "country": "EC", "kind": "banco",
     "domains": ["bancoguayaquil.com"], "aliases": ["bancoguayaquil"]},
    {"name": "Banco Produbanco", "country": "EC", "kind": "banco",
     "domains": ["produbanco.com"], "aliases": ["produbanco"]},
    {"name": "Banco del Austro", "country": "EC", "kind": "banco",
     "domains": ["austro.com.ec"], "aliases": ["bancodelaustro"]},
    {"name": "Banco del Pacífico", "country": "EC", "kind": "banco",
     "domains": ["bancodelpacifico.com"], "aliases": ["bancodelpacifico"]},
    {"name": "Banco Internacional", "country": "EC", "kind": "banco",
     "domains": ["bancointernacional.com"], "aliases": ["bancointernacional"]},
    {"name": "BanEcuador", "country": "EC", "kind": "banco",
     "domains": ["banecuador.fin.ec"], "aliases": ["banecuador"]},
    {"name": "DeUna", "country": "EC", "kind": "fintech",
     "domains": ["deuna.com"], "aliases": ["deuna"]},
    {"name": "Claro Ecuador", "country": "EC", "kind": "telecom",
     "domains": ["claro.com.ec"], "aliases": ["claroeecuador"]},
    {"name": "Movistar Ecuador", "country": "EC", "kind": "telecom",
     "domains": ["movistar.com.ec"], "aliases": ["movistarecuador"]},
    {"name": "CNT", "country": "EC", "kind": "telecom",
     "domains": ["cnt.gob.ec"], "aliases": ["cnt"]},

    # ── Paraguay ──────────────────────────────────────────────────────────
    {"name": "Itaú Paraguay", "country": "PY", "kind": "banco",
     "domains": ["itau.com.py"], "aliases": ["itauparaguay"]},
    {"name": "Banco Continental", "country": "PY", "kind": "banco",
     "domains": ["bancocontinental.com.py"], "aliases": ["bancocontinental"]},
    {"name": "Ueno Bank", "country": "PY", "kind": "banco",
     "domains": ["ueno.com.py"], "aliases": ["ueno"]},
    {"name": "Banco Familiar", "country": "PY", "kind": "banco",
     "domains": ["familiar.com.py"], "aliases": ["bancofamiliar"]},
    {"name": "Sudameris", "country": "PY", "kind": "banco",
     "domains": ["sudameris.com.py"], "aliases": ["sudameris"]},
    {"name": "Tigo Paraguay", "country": "PY", "kind": "telecom",
     "domains": ["tigo.com.py"], "aliases": ["tigoparaguay"]},
    {"name": "Personal Paraguay", "country": "PY", "kind": "telecom",
     "domains": ["personal.com.py"], "aliases": ["personalparaguay"]},
    {"name": "Claro Paraguay", "country": "PY", "kind": "telecom",
     "domains": ["claro.com.py"], "aliases": ["claroparaguay"]},

    # ── Uruguay ───────────────────────────────────────────────────────────
    {"name": "Banco República", "country": "UY", "kind": "banco",
     "domains": ["brou.com.uy"], "aliases": ["brou"]},
    {"name": "Santander Uruguay", "country": "UY", "kind": "banco",
     "domains": ["santander.com.uy"], "aliases": ["santanderuruguay"]},
    {"name": "Itaú Uruguay", "country": "UY", "kind": "banco",
     "domains": ["itau.com.uy"], "aliases": ["itauuruguay"]},
    {"name": "BBVA Uruguay", "country": "UY", "kind": "banco",
     "domains": ["bbva.com.uy"], "aliases": ["bbvauruguay"]},
    {"name": "Prex", "country": "UY", "kind": "fintech",
     "domains": ["prex.com.uy"], "aliases": ["prex"]},
    {"name": "Mercado Pago Uruguay", "country": "UY", "kind": "fintech",
     "domains": ["mercadopago.com.uy"], "aliases": ["mercadopagouruguay"]},
    {"name": "Antel", "country": "UY", "kind": "telecom",
     "domains": ["antel.com.uy"], "aliases": ["antel"]},

    # ── Venezuela ─────────────────────────────────────────────────────────
    {"name": "Banco de Venezuela", "country": "VE", "kind": "banco",
     "domains": ["bancodevenezuela.com"], "aliases": ["bancodevenezuela"]},
    {"name": "Banesco", "country": "VE", "kind": "banco",
     "domains": ["banesco.com"], "aliases": ["banesco"]},
    {"name": "Banco Mercantil", "country": "VE", "kind": "banco",
     "domains": ["mercantil.com"], "aliases": ["mercantil"]},
    {"name": "BBVA Provincial", "country": "VE", "kind": "banco",
     "domains": ["provincial.com"], "aliases": ["bbvaprovincial"]},
    {"name": "Banco Nacional de Crédito", "country": "VE", "kind": "banco",
     "domains": ["bnc.com.ve"], "aliases": ["bnc"]},
    {"name": "Banco Exterior", "country": "VE", "kind": "banco",
     "domains": ["bancoexterior.com"], "aliases": ["bancoexterior"]},
    {"name": "Movistar Venezuela", "country": "VE", "kind": "telecom",
     "domains": ["movistar.com.ve"], "aliases": ["movistarvenezuela"]},
    {"name": "Digitel", "country": "VE", "kind": "telecom",
     "domains": ["digitel.com.ve"], "aliases": ["digitel"]},

    # ── Costa Rica ────────────────────────────────────────────────────────
    {"name": "Banco Nacional de Costa Rica", "country": "CR", "kind": "banco",
     "domains": ["bncr.fi.cr"], "aliases": ["bncr"]},
    {"name": "Banco de Costa Rica", "country": "CR", "kind": "banco",
     "domains": ["bancobcr.com"], "aliases": ["bancobcr"]},
    {"name": "BAC Credomatic", "country": "CR", "kind": "banco",
     "domains": ["baccredomatic.com"], "aliases": ["baccredomatic"]},
    {"name": "Davivienda Costa Rica", "country": "CR", "kind": "banco",
     "domains": ["davivienda.cr"], "aliases": ["daviviendacostarica"]},
    {"name": "Banco Popular Costa Rica", "country": "CR", "kind": "banco",
     "domains": ["bancopopular.cr"], "aliases": ["bancopopularcr"]},
    {"name": "SINPE Móvil", "country": "CR", "kind": "fintech",
     "domains": ["sinpe.fi.cr"], "aliases": ["sinpe"]},
    {"name": "Kölbi", "country": "CR", "kind": "telecom",
     "domains": ["kolbi.cr"], "aliases": ["kolbi"]},

    # ── Panamá ────────────────────────────────────────────────────────────
    {"name": "Banco General", "country": "PA", "kind": "banco",
     "domains": ["bgeneral.com"], "aliases": ["bancogeneral"]},
    {"name": "Banistmo", "country": "PA", "kind": "banco",
     "domains": ["banistmo.com"], "aliases": ["banistmo"]},
    {"name": "BAC Panamá", "country": "PA", "kind": "banco",
     "domains": ["bacpanama.com"], "aliases": ["bacpanama"]},
    {"name": "Global Bank", "country": "PA", "kind": "banco",
     "domains": ["globalbank.com.pa"], "aliases": ["globalbank"]},
    {"name": "Caja de Ahorros", "country": "PA", "kind": "banco",
     "domains": ["cajaahorros.com.pa"], "aliases": ["cajadeahorros"]},
    {"name": "Yappy", "country": "PA", "kind": "fintech",
     "domains": ["yappy.com.pa"], "aliases": ["yappy"]},
    {"name": "Claro Panamá", "country": "PA", "kind": "telecom",
     "domains": ["claro.com.pa"], "aliases": ["claropanama"]},
    {"name": "Cable & Wireless Panamá", "country": "PA", "kind": "telecom",
     "domains": ["cwpanama.com"], "aliases": ["cwpanama"]},

    # ── República Dominicana ──────────────────────────────────────────────
    {"name": "Banreservas", "country": "DO", "kind": "banco",
     "domains": ["banreservas.com"], "aliases": ["banreservas"]},
    {"name": "Banco Popular Dominicano", "country": "DO", "kind": "banco",
     "domains": ["bancopopular.com.do"], "aliases": ["bancopopulardominicano"]},
    {"name": "BHD", "country": "DO", "kind": "banco",
     "domains": ["bhd.com.do"], "aliases": ["bhd"]},
    {"name": "Scotiabank Dominicana", "country": "DO", "kind": "banco",
     "domains": ["scotiabank.com.do"], "aliases": ["scotiabankdominicana"]},
    {"name": "Banco Caribe", "country": "DO", "kind": "banco",
     "domains": ["bancocaribe.com.do"], "aliases": ["bancocaribe"]},
    {"name": "Claro Dominicana", "country": "DO", "kind": "telecom",
     "domains": ["claro.com.do"], "aliases": ["clarodominicana"]},
    {"name": "Altice", "country": "DO", "kind": "telecom",
     "domains": ["altice.com.do"], "aliases": ["altice"]},

    # ── Guatemala ─────────────────────────────────────────────────────────
    {"name": "Banrural", "country": "GT", "kind": "banco",
     "domains": ["banrural.com.gt"], "aliases": ["banrural"]},
    {"name": "Banco Industrial", "country": "GT", "kind": "banco",
     "domains": ["bi.com.gt"], "aliases": ["bancoindustrial"]},
    {"name": "G&T Continental", "country": "GT", "kind": "banco",
     "domains": ["gytcontinental.com.gt"], "aliases": ["gytcontinental"]},
    {"name": "BAC Guatemala", "country": "GT", "kind": "banco",
     "domains": ["baccredomatic.com.gt"], "aliases": ["bacguatemala"]},
    {"name": "Bantrab", "country": "GT", "kind": "banco",
     "domains": ["bantrab.com.gt"], "aliases": ["bantrab"]},
    {"name": "Tigo Guatemala", "country": "GT", "kind": "telecom",
     "domains": ["tigo.com.gt"], "aliases": ["tigoguatemala"]},
    {"name": "Claro Guatemala", "country": "GT", "kind": "telecom",
     "domains": ["claro.com.gt"], "aliases": ["claroguate"]},

    # ── El Salvador ───────────────────────────────────────────────────────
    {"name": "BAC El Salvador", "country": "SV", "kind": "banco",
     "domains": ["baccredomatic.com.sv"], "aliases": ["bacelsalvador"]},
    {"name": "Banco Agrícola", "country": "SV", "kind": "banco",
     "domains": ["bancoagricola.com"], "aliases": ["bancoagricola"]},
    {"name": "Banco Cuscatlán", "country": "SV", "kind": "banco",
     "domains": ["bancocuscatlan.com"], "aliases": ["bancocuscatlan"]},
    {"name": "Davivienda El Salvador", "country": "SV", "kind": "banco",
     "domains": ["davivienda.com.sv"], "aliases": ["daviviendaoelsalvador"]},
    {"name": "Banco Hipotecario", "country": "SV", "kind": "banco",
     "domains": ["bancohipotecario.com.sv"], "aliases": ["bancohipotecario"]},
    {"name": "Tigo El Salvador", "country": "SV", "kind": "telecom",
     "domains": ["tigo.com.sv"], "aliases": ["tigoelsalvador"]},
    {"name": "Claro El Salvador", "country": "SV", "kind": "telecom",
     "domains": ["claro.com.sv"], "aliases": ["claroelsalvador"]},

    # ── Honduras ──────────────────────────────────────────────────────────
    {"name": "Banco Atlántida", "country": "HN", "kind": "banco",
     "domains": ["bancoatlantida.com"], "aliases": ["bancoatantida", "atlantida"]},
    {"name": "Banco Ficohsa", "country": "HN", "kind": "banco",
     "domains": ["ficohsa.com"], "aliases": ["ficohsa"]},
    {"name": "BAC Honduras", "country": "HN", "kind": "banco",
     "domains": ["baccredomatic.hn"], "aliases": ["bachonduras"]},
    {"name": "Banpaís", "country": "HN", "kind": "banco",
     "domains": ["banpais.hn"], "aliases": ["banpais"]},
    {"name": "Tigo Honduras", "country": "HN", "kind": "telecom",
     "domains": ["tigo.hn"], "aliases": ["tigohonduras"]},
    {"name": "Claro Honduras", "country": "HN", "kind": "telecom",
     "domains": ["claro.hn"], "aliases": ["clarohonduras"]},

    # ── Nicaragua ─────────────────────────────────────────────────────────
    {"name": "BAC Nicaragua", "country": "NI", "kind": "banco",
     "domains": ["baccredomatic.com.ni"], "aliases": ["bacnicaragua"]},
    {"name": "Banpro", "country": "NI", "kind": "banco",
     "domains": ["banpro.com.ni"], "aliases": ["banpro"]},
    {"name": "Lafise", "country": "NI", "kind": "banco",
     "domains": ["lafise.com"], "aliases": ["lafise"]},
    {"name": "Ficohsa Nicaragua", "country": "NI", "kind": "banco",
     "domains": ["ficohsa.com.ni"], "aliases": ["ficohsanicaragua"]},
    {"name": "Claro Nicaragua", "country": "NI", "kind": "telecom",
     "domains": ["claro.com.ni"], "aliases": ["claronnicaragua"]},
    {"name": "Tigo Nicaragua", "country": "NI", "kind": "telecom",
     "domains": ["tigo.com.ni"], "aliases": ["tigonicaragua"]},

    # ── Bolivia ───────────────────────────────────────────────────────────
    {"name": "Banco Nacional de Bolivia", "country": "BO", "kind": "banco",
     "domains": ["bnb.com.bo"], "aliases": ["bnabolivia"]},
    {"name": "Banco Mercantil Santa Cruz", "country": "BO", "kind": "banco",
     "domains": ["bmsc.com.bo"], "aliases": ["bmsc"]},
    {"name": "BISA", "country": "BO", "kind": "banco",
     "domains": ["bisa.com.bo"], "aliases": ["bisa"]},
    {"name": "Banco Unión", "country": "BO", "kind": "banco",
     "domains": ["bancounion.com.bo"], "aliases": ["bancounion"]},
    {"name": "Tigo Bolivia", "country": "BO", "kind": "telecom",
     "domains": ["tigo.com.bo"], "aliases": ["tigobolivia"]},
    {"name": "Entel Bolivia", "country": "BO", "kind": "telecom",
     "domains": ["entel.bo"], "aliases": ["entelbolivia"]},
]

# TLDs de bajo costo / frecuentemente usados en fraudes
SUSPICIOUS_TLDS = [
    ".xyz", ".click", ".top", ".info", ".live", ".work", ".support",
    ".tk", ".ml", ".ga", ".cf", ".gq", ".icu", ".buzz", ".loan", ".win",
    ".zip", ".mov", ".mom", ".lol", ".vip", ".club", ".online", ".site",
    ".review", ".stream", ".money", ".party", ".country", ".download",
    ".rest", ".cyou", ".sbs", ".shop", ".store", ".link", ".fit", ".cam",
]


def _normalizar_texto(valor: str) -> str:
    """Minúsculas y sin acentos para comparar marcas."""
    descompuesto = unicodedata.normalize("NFKD", valor or "")
    return "".join(c for c in descompuesto if not unicodedata.combining(c)).lower().strip()


def _normalizar_dominio(dominio: Optional[str]) -> str:
    texto = (dominio or "").strip().lower()
    texto = re.sub(r"^[a-z]+://", "", texto)
    texto = texto.split("/")[0].split("?")[0].split("#")[0]
    if "@" in texto:
        texto = texto.split("@")[-1]
    texto = texto.split(":")[0].strip(".")
    if texto.startswith("www."):
        texto = texto[4:]
    return texto


def buscar_marca_por_dominio(dominio: Optional[str]) -> Optional[dict]:
    """Devuelve la marca cuyo dominio oficial coincide exactamente."""
    host = _normalizar_dominio(dominio)
    if not host:
        return None
    for brand in KNOWN_BRANDS:
        for oficial in brand["domains"]:
            dom = _normalizar_dominio(oficial)
            if host == dom or host.endswith("." + dom):
                return {
                    "name": brand["name"],
                    "country": brand["country"],
                    "country_name": COUNTRY_NAMES.get(brand["country"], brand["country"]),
                    "kind": brand["kind"],
                    "domain": oficial,
                }
    return None


def listar_marcas(
    country: Optional[str] = None,
    kind: Optional[str] = None,
    query: Optional[str] = None,
) -> list[dict]:
    """Filtra el catálogo por país, tipo o texto libre."""
    country_norm = (country or "").strip().upper()
    kind_norm = _normalizar_texto(kind or "")
    query_norm = _normalizar_texto(query or "")
    resultados = []
    for brand in KNOWN_BRANDS:
        if country_norm and brand["country"] != country_norm:
            continue
        if kind_norm and _normalizar_texto(brand["kind"]) != kind_norm:
            continue
        if query_norm:
            texto = _normalizar_texto(
                " ".join([brand["name"], brand["country"], brand["kind"], " ".join(brand["domains"])])
            )
            if query_norm not in texto:
                continue
        resultados.append({
            "name": brand["name"],
            "country": brand["country"],
            "country_name": COUNTRY_NAMES.get(brand["country"], brand["country"]),
            "kind": brand["kind"],
            "domains": list(brand["domains"]),
            "aliases": list(brand.get("aliases", [])),
        })
    return resultados


def estadisticas_catalogo() -> dict:
    """Resumen verificable del catálogo para endpoints y documentación."""
    paises = sorted({brand["country"] for brand in KNOWN_BRANDS})
    tipos = sorted({brand["kind"] for brand in KNOWN_BRANDS})
    por_pais: dict[str, int] = {}
    por_tipo: dict[str, int] = {}
    for brand in KNOWN_BRANDS:
        por_pais[brand["country"]] = por_pais.get(brand["country"], 0) + 1
        por_tipo[brand["kind"]] = por_tipo.get(brand["kind"], 0) + 1
    return {
        "marcas": len(KNOWN_BRANDS),
        "dominios": sum(len(brand["domains"]) for brand in KNOWN_BRANDS),
        "paises": len(paises),
        "tipos": tipos,
        "por_pais": dict(sorted(por_pais.items())),
        "por_tipo": dict(sorted(por_tipo.items())),
    }
