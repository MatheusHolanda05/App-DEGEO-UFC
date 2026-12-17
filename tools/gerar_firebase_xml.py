"""Gera android_res/values/firebase.xml a partir do google-services.json.

Esse XML faz o Firebase iniciar sozinho quando o app (ou a notificação em segundo plano) abre,
sem precisar do plugin Gradle. Rode antes de 'buildozer android ...':

    python3 tools/gerar_firebase_xml.py caminho/para/google-services.json

O arquivo gerado fica em android_res/ (ignorado pelo Git).
"""
import json
import os
import sys
from xml.sax.saxutils import escape

PACOTE = "br.com.matheusholanda.degeo"


def main():
    if len(sys.argv) != 2:
        sys.exit("Uso: python3 tools/gerar_firebase_xml.py caminho/para/google-services.json")
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        dados = json.load(f)
    info = dados["project_info"]
    clientes = dados["client"]
    cliente = next((c for c in clientes
                    if c["client_info"]["android_client_info"]["package_name"] == PACOTE), None)
    if cliente is None:
        sys.exit(f"O google-services.json não tem o app {PACOTE}.")
    valores = {
        "google_app_id": cliente["client_info"]["mobilesdk_app_id"],
        "google_api_key": cliente["api_key"][0]["current_key"],
        "gcm_defaultSenderId": info["project_number"],
        "project_id": info["project_id"],
    }
    if info.get("storage_bucket"):
        valores["google_storage_bucket"] = info["storage_bucket"]
    pasta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "android_res", "values")
    os.makedirs(pasta, exist_ok=True)
    linhas = ['<?xml version="1.0" encoding="utf-8"?>', "<resources>"]
    linhas += [f'    <string name="{k}" translatable="false">{escape(v)}</string>' for k, v in valores.items()]
    linhas.append("</resources>")
    destino = os.path.join(pasta, "firebase.xml")
    with open(destino, "w", encoding="utf-8") as f:
        f.write("\n".join(linhas) + "\n")
    print("Gerado:", destino)


if __name__ == "__main__":
    main()
