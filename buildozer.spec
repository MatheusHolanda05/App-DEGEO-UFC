[app]
title = DEGEO UFC
package.name = degeo
package.domain = br.com.matheusholanda
version = 1.0.0

source.dir = .
source.include_exts = py,png,jpg,kv,atlas,json
source.exclude_dirs = backend,data,models,repositories,tools,tests,.venv,venv,__pycache__,.buildozer,bin,.git,.github,android_res
source.exclude_patterns = test_*.py,migracao_dados.py,logs_atualizacoes.json,render.yaml,readme.md

requirements = python3,kivy==2.3.0,requests,urllib3,idna,charset-normalizer,certifi,plyer,pyjnius

icon.filename = %(source.dir)s/assets/logo_ufc.png
presplash.filename = %(source.dir)s/assets/logo_ufc.png

orientation = portrait
fullscreen = 0

# Permissões. READ_MEDIA_* será decidido quando o seletor de arquivos for ajustado.
android.permissions = INTERNET,POST_NOTIFICATIONS

android.api = 34
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.enable_androidx = True

# Firebase Cloud Messaging (push). Os dados do projeto vêm do android_res/values/firebase.xml,
# gerado por tools/gerar_firebase_xml.py a partir do google-services.json.
android.gradle_dependencies = com.google.firebase:firebase-messaging:23.4.1
android.add_resources = android_res/values:values

# AAB é o formato exigido pela Play Store (o debug gera APK para testar no celular).
android.release_artifact = aab

[buildozer]
log_level = 2
warn_on_root = 1
